LLM Inference: Prefill, Decode, Batching, Latency and Cost 

# LLM Inference: Prefill, Decode, Batching, Latency and Cost 

Nov 2, 2026 · @nitesh fagoon 

## 1. Generating a reply has two parts 

A reply is produced in two parts that behave very differently, and that difference explains almost everything about speed and cost. 

1. **Reading your prompt.** The model processes all the tokens you sent. This is called **prefill** . 

2. **Writing the answer.** The model produces one token, then the next, then the next. This is called **decode** . 

Each decode step takes all tokens so far, runs the transformer, gets a probability distribution for the next token, picks one, appends it, and repeats. The KV cache (section 4) is what lets each decode step handle only the new token instead of the whole conversation, with exactly the same output. 

## 2. What a GPU does: arithmetic and moving data 

A GPU does two kinds of work, and whichever one is the bigger job decides how long a step takes. 

- **Arithmetic:** multiplying and adding numbers. **FLOPs** just means "number of arithmetic operations". More FLOPs means more arithmetic to do. 

- **Moving data:** the model's weights (billions of numbers) are stored in the GPU's memory. Before the GPU can use a weight in arithmetic, that weight must be read from memory. 

Memory and calculators are separate things. GPU memory is only a place to **store** data: the weights and the KV caches. The arithmetic is done by thousands of small calculating units on the chip, each doing one multiply-add at a time. "Parallel" means many of those units work at the same moment, but their number is fixed, so the GPU has a large but fixed capacity. 

Reference numbers used throughout these notes (7B-parameter model in fp16, A100class GPU, approximate): 

Page 1 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

|Quantity|Value|
|---|---|
|Weights size|~14 GB (2 bytes per parameter)|
|GPU memory|80 GB|
|Memory read speed (bandwidth)|~2,000 GB/s|
|Calculating capacity|~300 trillion operations/s (300e12)|
|Arithmetic per token|~14 billion operations (14e9), about 2 per<br>parameter|
|KV cache per token|~0.5 MB (2 × 32 layers × 4096 hidden size × 2<br>bytes)|
|Weights read time|14 GB / 2,000 GB/s ≈ 7 ms|



## 3. Prefill: lots of arithmetic per weight read 

Prefill is limited by how fast the GPU can calculate, because the weights are read once and then used on every prompt token. 

Say your prompt has 1,000 tokens. The model reads its weights from memory **once** and uses each weight on all 1,000 tokens in the same pass. So per weight read there are 1,000 times as many calculations. Arithmetic is the bigger job, so the time is set by **how fast the GPU can calculate** . This is called being compute-bound. 

Prefill also builds the KV cache: the K and V values for every prompt token are computed in this one pass and stored for later decode steps. 

In attention, every token computes a score against every earlier token, so a prompt of N tokens needs about N × N scores. That part grows faster than the prompt itself (see section 6). 

## 4. Decode: little arithmetic per weight read 

Decode is limited by how fast data can be read from memory, because every token must pay the full cost of reading all the weights. 

To generate one token, the model still reads **all** the weights, but uses them for only one token. For the 7B model: 

Page 2 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

#### 14 GB / 2,000 GB/s ≈ 7 ms 

The arithmetic for one token is small and finishes quickly, but the GPU has to wait for the weights to be read. So each decode step takes at least about 7 ms, no matter how fast the arithmetic is. That gives roughly 140 tokens per second at most (for one user). This is called being memory-bandwidth-bound. 

Per-step time at batch size 1 is about: 

step time ≈ (weight bytes + KV cache bytes) / memory bandwidth 

### KV cache recap 

The KV cache stores the K and V values of all previous tokens so they are not recomputed. It is an exact optimization: the output does not change. 

- **Why it is valid:** with the causal mask, a token only looks at itself and earlier tokens, so old tokens' hidden states never change when a new token is added. Their K and V at every layer stay identical. 

- **Why K and V, not Q:** a query is only used to compute that same position's output, which is already done. The new token needs its own query, plus the K and V of all tokens so far. 

- **Cost: memory.** Per token: 2 (K and V) × layers × hidden size × bytes per value. For the 7B example that is ~0.5 MB per token, so 4,000 tokens ≈ 2 GB per sequence. 

- **Effect on speed:** each decode step reads the weights **and** the cache. The longer the conversation, the bigger the cache, so each step reads more data and takes a bit longer. 

Where the cache works: 

|Situation|KV cache?|Why|
|---|---|---|
|Training|Not useful|The whole sequence is<br>processed in parallel in one<br>pass, so there are no sequential<br>steps to save|
|Decoder masked self-|Yes, grows by one entry|Causal mask, so old K/V are|
|attention (inference)|per generated token|fixed|
|Decoder cross-attention|Yes, fixed size|K/V come from the encoder|
|(encoder-decoder models)||output, computed once|



Page 3 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

|Situation|KV cache?|Why|
|---|---|---|
|Encoder self-attention|No|Bidirectional: a new token|
|(standard)||changes all earlier<br>representations. It runs once<br>over the full input|
|Causal / streaming encoder|Yes|Architecture made causal, so<br>old K/V are fixed|



The rule: KV caching is valid when old positions' representations don't depend on newer positions. 

## 5. TTFT and total time 

You wait for the whole prompt to be read before the first word appears, and then every output token takes its own sequential step. 

**TTFT** means **time to first token** : how long you wait from sending the request until the first word of the answer appears. That wait is the prefill. The model must finish reading the whole prompt before it can produce token 1. Short prompt: short wait. Long prompt: longer wait. 

total time = TTFT + (number of output tokens × time per token) 

Time per token is the decode step time. Output tokens cannot be produced in parallel, because token 5 depends on tokens 1 to 4: the model must know what it already wrote before choosing the next token. So 1,000 output tokens means 1,000 steps, one after another. 

Example: 500 tokens at 10 ms per step ≈ 5 seconds of generation, ignoring the prompt. Per-step time goes up when the KV cache is bigger (more data to read per step) or when the batch is large enough that arithmetic becomes the longer job (section 8). 

## 6. Parallel does not mean free 

Processing tokens in parallel means they are done together, but the total amount of work still grows with the number of tokens, so a longer prompt still takes longer. 

Page 4 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

Processing a token means doing a fixed amount of arithmetic on it. In prefill the GPU does that arithmetic for all prompt tokens at the same time. But the GPU has a fixed number of calculating units and a fixed capacity: about 300 trillion operations per second when every unit is busy. This is a **rate** (a speed limit), not a time window after which parallelism breaks. 

There are two regimes, where work means the number of arithmetic operations: 

- **Work smaller than what the units can handle at once:** some units sit idle. Adding more work uses those idle units, so time does not change. Extra work is free. 

- **Work larger than that:** every unit is busy. Extra work has to wait for a unit to free up, so time grows in proportion to the work. Time = work / capacity. 

Examples with the 7B model (14e9 operations per token): 

- A short prompt of ~20 tokens does not fill the GPU, so it takes about the same time as 1 token. 

- 1,000 tokens = 14 trillion operations, which at full capacity is about 45 ms at best (real systems take longer). 

- 10,000 tokens = 10× the work, so about 10× the time. 

Attention adds a second reason. Every token scores against every earlier token, so N tokens need about N × N scores. Going from 1,000 to 2,000 tokens means 4× as many scores, not 2×. For very long prompts, prefill time grows faster than linearly. 

What parallelism does buy you: time does not depend on a token's position in the sequence. If prefill were sequential, 1,000 tokens would need 1,000 separate passes, each reading all the weights (~7 ms each), so roughly 7 seconds. Done in parallel it is one pass with the weights read once, maybe a few hundred milliseconds. So parallelism makes prefill much faster than decoding the same number of tokens, but it does not make it constant. 

So a 100-token prompt is likely in the "free extra work" regime (the GPU is under-filled), while a 10,000-token prompt fills the GPU completely, so its time grows with length. 

## 7. Batching: serving several users in one step 

Batching shares the cost of reading the weights across many users, so each token gets cheaper. 

Page 5 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

**The problem.** In decode, each step reads all the weights (about 14 GB for the 7B example) to produce just **one** token for **one** user. The arithmetic is small, so the calculating units are mostly idle while the GPU waits for data. That is wasteful. 

**The idea.** Suppose 8 users are each waiting for their next token. Instead of 8 separate steps, the GPU does **one** step: 

1. Read the weights from memory **once** . 

2. Use those weights to compute the next token for all 8 users. 

This is **batching** , and here the batch size is 8. Each user is still getting one token per step, and their tasks are independent, so the calculations run in parallel using the same weights. 

**What a step is.** One step is one round of the model producing one new token for every user in the batch. Step time is how many milliseconds that round takes. If a step takes 7 ms, each user gets one new token every 7 ms. 

**Why it is almost free.** Reading the weights is the slow part (~7 ms). Using them for 8 tokens instead of 1 needs a bit more arithmetic, but the GPU had idle units, so the step still takes about 7 ms: 

Batch of 1: ~7 ms per step, 1 token per 7 ms. 

Batch of 8: ~7 ms per step, 8 tokens per 7 ms. 

Same time, 8× the output. The cost of reading the weights is now shared across 8 users, so the cost per token drops by about 8×. Doubling the batch from 1 to 2 barely changes step time, because the step was waiting on memory, not arithmetic. 

The weights are shared, but each user has their **own** KV cache, which each step must also read and which must fit in memory (section 9). 

## 8. Why the step stays at 7 ms up to ~150 users 

Reading weights and calculating overlap, so the step takes as long as the longer of the two jobs, and about 150 tokens' worth of arithmetic fits inside the 7 ms the reading already takes. 

**Reading and calculating overlap.** The GPU does not wait for all 14 GB to arrive before it starts calculating. Weights are read in small pieces, layer by layer, and in smaller chunks within each layer. As soon as one piece arrives, the GPU calculates with it while the next piece is already being read: 

Page 6 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

read piece 1 → read piece 2 → read piece 3 → ... 

calc piece 1 → calc piece 2 → ... 

The step ends when the **last piece** has been read and calculated with. If calculating keeps up with reading, the step takes about as long as the reading alone, ~7 ms. 

**Why 7 ms is a floor.** Every weight must be read once per step, and reading 14 GB at 2,000 GB/s cannot take less than 7 ms. No matter how few users there are or how little arithmetic, the step cannot finish before the last weight arrives. 

**Where 150 comes from.** During those 7 ms, calculating capacity is going to waste while the GPU waits for data: 

300e12 operations/s × 0.007 s = 2.1e12 operations 

One token needs 14e9 operations, so: 

2.1e12 / 14e9 ≈ 150 tokens 

That is the number of tokens' worth of arithmetic that fits inside the 7 ms the GPU is already forced to spend reading weights. Each piece of weight that arrives is used on all the users' tokens, then discarded. 

**Two jobs per step, compared by time.** "Bigger" means takes more time, not just more calculations. Job A is reading the weights (~7 ms). Job B is the arithmetic, which takes about N × 0.05 ms for N users once the units are fully busy (14e9 / 300e12 ≈ 0.05 ms per token). 

|Batch size N|Arithmetic time (Job B)|Step time|
|---|---|---|
|1 to ~50|well under 7 ms (GPU under-filled, extra users are<br>free)|~7 ms|
|100|~5 ms|~7 ms|
|~150|~7 ms (crossover)|~7 ms|
|400|400 × 14e9 = 5.6e12 operations, ~19 ms|~19 ms|



**Past ~150 users the arithmetic is still done in parallel.** What stops is that it is free. All units are busy, so extra work queues behind other work, and each extra user adds about 0.05 ms. The step ends when the calculating ends, which is later than the reading. 

Page 7 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

If the GPU could read weights twice as fast (14 GB in 3.5 ms), the arithmetic that fits in the step halves (300e12 × 0.0035 / 14e9 ≈ 75), so the crossover would drop to about 75 users. 

## 9. What limits batching: arithmetic and KV cache memory 

Batching cannot grow forever: arithmetic catches up at ~150 users, and KV caches fill GPU memory, usually long before that. 

**Limit 1: arithmetic catches up.** Each extra user adds a little arithmetic. Past the crossover (~150 users for this GPU and model), arithmetic becomes the longer job and step time starts to rise. The GPU is then fully used, and adding users no longer makes tokens cheaper. 

**Limit 2: KV cache memory.** The weights are shared, but each user has their **own** KV cache. The leftover memory does not do arithmetic; it only **stores** these caches. 

memory left for caches ≈ 80 GB − 14 GB = 66 GB 

|Context per user|Cache per user (~0.5 MB/token)|Users that fit in 66 GB|
|---|---|---|
|4,000 tokens|~2 GB|~33|
|32,000 tokens|~16 GB|~4|



To reach 150 users, each cache must be under about 0.44 GB (66 / 150), which is about 900 tokens of context for the 7B example. With longer contexts, memory caps the batch before arithmetic does, so you never reach the 150 sweet spot. 

Example: with 2,000 tokens of context per user (~1 GB of cache), about 66 users fit. Memory limits the batch first, well below the ~150 arithmetic limit. 

There is also a second effect: each step must read **every** user's cache, so with big caches the step time itself gets longer, which lowers tokens per second further. 

## 10. Cost: GPU time divided by tokens produced 

Cost per token is the GPU's fixed cost per second divided by the tokens it produces per second, so anything that lowers tokens per second raises the price of each token. 

**Cost is based on time, not on number of calculations.** What the provider pays for is GPUhours: renting or owning the GPU, power, and so on. That cost is roughly fixed per second whether the GPU is busy or idle. 

Page 8 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

cost per token = (GPU cost per second) / (tokens produced per second) 

The provider wants as many tokens per second as possible from the same GPU. The price you see per token is this ratio, plus margin. Providers set one price per token for everyone, based on the average cost, not a split per step. 

**Why more users lowers the cost per token.** The GPU costs the same per second regardless of batch size. In a 7 ms step, batch of 1 gives 1 token and batch of 150 gives 150 tokens. Same cost, more tokens, so each token costs less. More users in a batch never raises the cost per token. 

**Worked example (compute only, optimistic).** A GPU at $2 per hour costs $2 / 3,600 s ≈ $0.00056 per second, so one 7 ms step ≈ $0.0000039. Split across 150 tokens, that is roughly $0.000000026 per token, about $0.03 per million tokens. This assumes the weights-read-limited step and that all caches fit in memory. Real prices are higher because of idle time, long contexts, and margin. 

**Why long contexts raise the cost per token.** Long contexts do not make one token need more calculation. They make fewer users fit in memory, so fewer tokens come out per second from the same GPU: 

- Short contexts (2 GB per user): ~33 users, so each step produces 33 tokens and the fixed GPU cost is spread over 33 tokens. 

- Long contexts (16 GB per user): ~4 users, so each step produces 4 tokens and the same cost is spread over 4 tokens. 

The whole chain in one line: 

longer context → bigger KV cache per user → fewer users fit in memory → fewer tokens per second from the GPU → higher cost per token. 

Example: a $2/hour GPU producing 1,000 tokens/s with long contexts costs about $0.56 per million tokens, while 4,000 tokens/s with short contexts costs about $0.14 per million. The second is 4× cheaper. 

**Why output tokens cost more than input tokens.** 

- **Input tokens (prefill):** processed together, with the weights read once for the whole prompt. Efficient. 

- **Output tokens (decode):** produced one step at a time. Each one needs a step, occupies a batch slot, and grows the cache until the answer ends. 

So an output token uses more of the GPU's time and memory than an input token, and the price reflects that. 

Page 9 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

## 11. Long prompts, long outputs, reasoning models, prompt caching 

Every one of these cases is the same mechanics from sections 3 to 10 showing up in a different place: prefill compute, sequential decode steps, KV cache memory, and batch size. 

### Long prompts 

- **TTFT rises.** Prefill is compute-heavy: a few hundred ms at 4k tokens and several seconds at 32k+ (rough figures for a 7B model). It grows linearly for the projection and feedforward work, and quadratically for the attention part. 

- **KV memory rises linearly.** 100k tokens ≈ 50 GB for this 7B configuration, for a single sequence. 

- **Decode slows down.** Each step reads that large cache. At batch size 1 with a 32k context (~16 GB of cache), step time is about (14 + 16) GB / 2,000 GB/s ≈ 15 ms instead of 7 ms. 

- **Concurrency drops.** The caches fill memory, so fewer users fit in a batch and cost per token rises. 

Common mitigations, each targeting one of these: 

- **Grouped-query attention:** fewer K/V heads (for example 8 instead of 32), so the cache is 4× smaller. 

- **KV quantization:** store K/V in 8-bit or lower. 

- **Paged attention:** allocate cache in blocks to avoid wasted memory from fragmentation. **Chunked prefill:** split long prefills so they don't block other users' decode steps. 

### Long outputs 

Each generated token adds one K/V entry per layer, so the cache grows during generation. Per-step time creeps up slightly as the cache grows, and the sequence holds its memory until it finishes. The dominant effect is still linear: n output tokens means n sequential steps, which is the main reason long outputs feel slow. 

### Reasoning models 

A reasoning model generates a long chain of thought before the final answer, often thousands to tens of thousands of tokens. All of those are **decode tokens** , so every effect above applies at once: 

Page 10 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

- **Latency:** thousands of sequential steps before the answer starts. Wall-clock time scales with thinking length. 

- **Cost:** thinking tokens are generated by decode and are typically billed as output tokens, even if you don't see them. 

- **Memory:** the reasoning tokens stay in the KV cache while the answer is generated, and the user holds a batch slot for a long time. That blocks the slot from other users, so each request costs more. 

- **Compute traded for quality:** the model spends more forward passes per answer, and each pass is cheap in FLOPs but expensive in memory reads. 

### Prompt caching 

Prompt caching is the KV cache idea applied across requests. Because of causality, the K/V for a prompt prefix depend only on that prefix. If a new request starts with the exact same tokens as an earlier one, the server can reuse the stored K/V and skip prefill for that part. 

For you as a backend engineer: 

- Put static content (system prompt, documents, tool definitions) **first** and variable content **last** . 

- Any change at position p invalidates the cache from p onward, because all later K/V depended on it. 

## 12. Summary and terms 

Prefill is fast per token because the work is shared across many tokens; decode is slow per token because every token pays the full cost of reading the weights, and batching is how that cost gets shared. 

|Factor|Mechanism|Effect|
|---|---|---|
|Prompt length|Prefill compute + KV size|Higher TTFT, more memory, slower<br>decode steps|
|Output length|Sequential decode steps|Latency linear in tokens|
|Batch size|Weights read once per step, KV<br>per sequence|Lower cost per token, until<br>arithmetic catches up (~150 users)<br>or KV caches fill memory|



Page 11 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

|Factor|Mechanism|Effect|
|---|---|---|
|Context length|Bigger KV cache per user|Fewer users fit, fewer tokens per|
|per user||second, higher cost per token|
|Shared prefix|K/V depend only on earlier<br>tokens|Prompt caching skips prefill|
|Reasoning|Very long decode|Higher latency, output-token cost,<br>cache and batch slot held longer|



#### Key ideas to keep: 

- Prefill is limited by calculating speed (compute-bound). Decode is limited by memory reading speed (memory-bandwidth-bound). 

- 7 ms is a floor for a decode step because all the weights must be read once per step. Reading and calculating overlap, so a step takes about the longer of the two. 

- Parallel means many operations at once, not infinite capacity. Under-filled GPU: more work is free. Fully busy GPU: more work costs proportional time. 

- Cost is GPU time divided by tokens produced. Batching spreads the same cost over more tokens; long contexts reduce how many users fit. 

- Memory stores weights and KV caches. It does not do arithmetic. 

### Terms 

|Term|Meaning|
|---|---|
|Prefill|Reading and processing all the prompt tokens in<br>one parallel pass|
|Decode|Generating the answer one token per step|
|TTFT|Time to first token: the wait for prefill to finish|
|FLOPs|Number of arithmetic operations (floating-point<br>operations)|
|Compute-bound|Time set by how fast the GPU can calculate|
|Memory-bandwidth-bound|Time set by how fast data can be read from GPU<br>memory|



Page 12 of 13 

LLM Inference: Prefill, Decode, Batching, Latency and Cost 

|Term|Meaning|
|---|---|
|Weights|The model's parameters (~14 GB for a 7B model in<br>fp16)|
|KV cache|Stored K and V values of all previous tokens, one<br>cache per user|
|Step|One round producing one new token for every user<br>in the batch|
|Batch size|Number of users served in the same step|
|Crossover|The batch size (~150 here) where arithmetic time<br>equals weight-read time|



Page 13 of 13 


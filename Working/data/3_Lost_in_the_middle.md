3. Lost in the middle 

# Lost in the Middle: Why LLMs Use the Start and End of a Prompt Better 

Nov 4, 2026 · @nitesh fagoon 

Models tend to use information at the start and the end of a prompt better than information in the middle, and nobody fully knows why. 

This pattern is called **lost in the middle** . It was reported in the paper “Lost in the Middle: How Language Models Use Long Contexts” (Liu et al., 2023), mainly with question answering over many documents. When the document holding the answer was moved around, accuracy was highest when it was first or last, and lowest when it was in the middle. Plotted against position, accuracy looks like a U shape. 

This is part 3 of a series on long-context problems. When I first read the explanations for this, I got stuck on several of them, so here I go through them slowly. One honest note first: the causes are not proven. What follows are the main hypotheses, and I’ll say how strong each one is. 

## First, who produces the output? 

The next token is computed from the **last position** . Its query decides what to read from the context. Another position’s output only matters if the last position (or a later one) reads from it. 

So there are two kinds of influence on the answer: 

**Direct:** the last position’s query attends to a token’s key and pulls in its value. 

**Indirect:** the token’s information is first mixed into other positions’ hidden states, and the last position then reads those states in later layers. 

When I first heard “early tokens are attended to by everything after them”, my objection was: the final tokens sit closest to the output, yet no later token attends to them. That objection is correct, and it shows that two separate ideas were being mixed. Being **attended to by many tokens** is one idea. Being **close to the output position** is another. The three hypotheses below use them differently. 

Page 1 of 5 

3. Lost in the middle 

## Hypothesis 1: early tokens have more routes to the output 

With the causal mask, a token at position p in a sequence of N tokens can be attended to by N − p + 1 positions: 

|Token position|Positions that can attend to it|
|---|---|
|First|N|
|Middle|about N / 2|
|Last|1|



Through the layers, positions that attended to an early token carry its information in their hidden states, so the last position can pick it up from many places, not only from the token’s own key. That gives early tokens more routes to the output. 

How strong is this? Not very. The difference between “first” (N) and “middle” (N / 2) is small, so I treat this as a weak hypothesis. Also note that it explains the start only, not the end. 

## Hypothesis 2: attention sinks 

**The constraint.** Softmax forces every token’s weights to add up to 100%. A token can’t say “nothing here is relevant, take 0 from everyone”. Sometimes a token really has nothing useful to read, and it still has to hand out the full 100%. 

**Without a sink.** Say a token has 100 earlier tokens to look at, and none are relevant, so all scores are 0. Each gets 1 / 100 = 1% of the weight. The output is the average of 100 unrelated value vectors, which adds noise even though there was nothing useful to read. **With a sink.** The model learns two things during training: 

1. Give the **first token** a high score (say 8) when nothing else is relevant. 

2. Make the first token’s **value vector close to zero** , so reading from it adds almost nothing. 

Now the weights are: first token e^8 = 2,981, and 100 other tokens at e^0 = 1 each, so 100 in total. The sum is 3,081. 

Page 2 of 5 

3. Lost in the middle 

The first token gets 2,981 / 3,081 ≈ 97%. The other 100 tokens share about 3%. The output is about 0.97 × (value ≈ zero) + 0.03 × (a mix of unrelated tokens), which is almost nothing. So the sink works as a “do nothing” option: the weight has to go somewhere, and it goes to a token that contributes nothing. “Parking spare weight” means exactly this. 

**Why the first token.** Because of the causal mask, the first token is the only one that every position can see, even position 1. So it is the one place that is always available as a dump, and models learn to use it that way. Researchers observed this in trained models: the first few tokens receive large attention weights regardless of what they mean (the StreamingLLM work, Xiao et al., 2023, is one example). 

**How strong is this for lost in the middle?** The sink is well observed, but it only explains why the very start gets a lot of attention weight for structural reasons. It does not by itself prove that facts near the start are used better. And the sink is usually the first token or a few tokens, not the whole opening section. 

## Hypothesis 3: recency 

Recency means the model is biased toward using tokens that are close to the current position. There are two reasons: 

- **Position handling.** Most models encode position inside the q and k calculations in a way that makes scores tend to weaken as distance grows. Nearby tokens find it easier to score high. 

- **Training text.** In most text, the next word depends mostly on the last few words. In “The cat sat on the ___”, the answer comes from the last few tokens. The model learns that looking nearby usually pays off. 

Numbers (invented, for illustration). The same fact with the same meaning, and 1,000 other tokens scoring 0: 

|Position of the fact|Effective score|Weight|
|---|---|---|
|Close to the end|5|148 / (148 + 1,000) ≈ 13%|
|Middle|3 (distance penalty)|20 / (20 + 1,000) ≈ 2%|



A small drop in score, from 5 to 3, gives a large drop in weight. The model can still use a middle fact if its relevance score is high enough, but it has to overcome the penalty. 

Page 3 of 5 

3. Lost in the middle 

This is the best supported of the three for explaining why the end of the prompt works well: the end is right next to the position where generation starts. 

## Putting it together 

|Position|Possible reasons|How well supported|
|---|---|---|
|Start|Attention sink, more routes to the|Sink is well observed; its link to better use|
||output|of facts is not proven. Routes is weak|
|End|Next to the output position,|Well supported|
||recency||
|Middle|Gets neither advantage|Follows from the above|



None of this is a hard rule. How much the middle suffers depends on the model and the task, and newer models are reported to show less of the U shape. It has not disappeared, though. 

## What to do in practice 

- Put key instructions and key facts at the start or at the end of the prompt. 

- Put your question **after** long reference material. In a chat, the end of the prompt is also where your latest message sits, so it gets the recency advantage. 

- Restate the important instruction near the question, instead of trusting that something said 50,000 tokens earlier will be used. 

- Keep irrelevant material out, so there is less in the middle to lose things in (part 4 covers this). 

## Takeaways 

- Lost in the middle is an observed U-shaped pattern: start and end are used best, the middle worst. 

- Being attended to by many tokens and being close to the output are two different things. 

- The three main hypotheses are more routes, attention sinks and recency. They have different strengths of evidence, and the causes are not fully settled. 

Page 4 of 5 

3. Lost in the middle 

Where you place information in a prompt matters, so place it deliberately. 

Next in the series: context dilution, the problem that comes from _what_ is in the context, not just how much. 

Page 5 of 5 


1. Overview 

# Why LLMs Get Worse as Context Gets Longer 

Nov 4, 2026 · @nitesh fagoon 

A bigger context window means more text can fit in a request, but it does not mean the model uses all of that text equally well. 

I’m a backend engineer, and I’ve been learning how LLMs work from first principles. One thing I kept hearing from other engineers was “the model gets worse when the context is long.” Everyone has felt it: you paste a big document, or a chat runs for a long time, and the model misses a detail that is clearly in there. But when I asked _why_ , the answers were vague. 

So I went through it step by step. The first thing I learned is that “the model gets worse with long context” is not one problem. It is four different problems with four different causes. In this post I give a short overview of each. In the next three posts I go deep on attention degradation, lost in the middle, and context dilution. 

A quick reminder of the setup: the context window is the maximum number of tokens the model can process in **one request** . That count includes your prompt (the whole conversation so far plus your new message) and the tokens the model generates. Each turn is a new request, and the whole history goes in again every time. 

## The four problems 

### 1. Truncation 

Truncation means the system removes tokens so the request fits the window. The model never sees them. 

When a conversation grows past the limit, the app or API has to cut something. Usually that is the oldest messages, sometimes a middle section, or the request is rejected with an error. The model can’t tell that something is missing, so it answers confidently from what remains. A constraint or instruction that got cut simply stops applying. 

This is a system problem, not a model weakness. Nothing in the model is at fault. 

### 2. Attention degradation 

Here everything fits in the window, but the model uses it less well as it gets longer. 

Page 1 of 3 

1. Overview 

Attention turns scores into weights that add up to 100%. The more tokens there are, the more tokens compete for that 100%, so any one relevant token gets a smaller share unless the model learned to give it a much higher score. Quality usually falls gradually with length, not at a cliff. (Full post on this next.) 

### 3. Lost in the middle 

This is an observed pattern: models tend to use information near the **start** and the **end** of the context better than information in the **middle** . Accuracy plotted against position looks like a U shape. 

It was reported in the research paper “Lost in the Middle” (Liu et al., 2023). The causes are not fully known. The main hypotheses are early-token advantages (more routes to the output, attention sinks) and recency. (Full post on this later in the series.) 

### 4. Context dilution 

Dilution is about content, not length alone. The useful part of the context is a small fraction of it, and the rest is irrelevant, outdated, redundant, or conflicting. 

The output at each position is a weighted mix of the information from all the tokens it attends to. Irrelevant or old tokens that get some weight add noise to that mix. Long chats and retrieval systems that stuff many loosely related documents into the prompt cause it. (Full post on this at the end.) 

## Side by side 

|Problem|Cause|What the model sees|
|---|---|---|
|Truncation|The system removes tokens|Missing content|
|Attention|Softmax competition + long-sequence|All content, but uses it|
|degradation|training limits|less well|
|Lost in the middle|Position-dependent attention|All content, uses the<br>middle least|
|Context dilution|Too much irrelevant or conflicting<br>content|All content, some of it<br>misleading|



Page 2 of 3 

1. Overview 

The first one is a system problem. The other three are model problems that can make quality worse even when everything fits in the window. 

## What to do about it 

- Keep context focused. Remove what is no longer needed. 

- Summarize old turns, or start a new chat for a new task. 

- Retrieve only the relevant pieces instead of putting in the whole document set. 

- Put important material at the start or end, and put your question after long reference material. 

- Don’t assume a bigger window means equal quality at every length. Fitting in the window and being used well are different things. 

## Closing 

The main thing I took away: when a model misses something in a long prompt, first ask which of the four problems it is. If the content was cut, it’s truncation. If it was there but the model ignored it, it could be one of the other three, and each has a different fix. 

In the next posts I’ll explain how attention degradation, lost in the middle, and context dilution actually work, with small numbers you can check by hand. These are my notes from learning this, so if you spot a mistake, please tell me. 

Page 3 of 3 


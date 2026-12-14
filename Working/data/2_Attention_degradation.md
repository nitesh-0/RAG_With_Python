2. Attention degradation 

# Attention Degradation: Why a Relevant Token Loses Influence as Context Grows 

Nov 4, 2026 · @nitesh fagoon 

As the context gets longer, a relevant token gets a smaller share of the model’s attention, unless the model has learned to give it a much higher score. 

This is the first reason I understood for why LLMs get worse with long context, and it comes straight from how attention is calculated. In this post I’ll explain it with small numbers you can check by hand. This is part 2 of a series, and part 1 gives the overview of all four long-context problems. 

Before the example, I need to be clear on a few terms. I got confused on these myself, so I’ll define each one. 

## Attention from one token’s point of view 

Attention is calculated separately for each token. Take the token being computed right now and call it token _i_ . Only token _i_ ’s query is used here. 

**Score.** For every earlier token _j_ (including token _i_ itself), the model computes one number: 

```
s_{ij} = \frac{q_i \cdot k_j}{\sqrt{d}}
```

So “score 5” means one entry of Q·Kᵀ: the dot product of token _i_ ’s query with token _j_ ’s key, after scaling. A high score means the query and that key point in similar directions. 

**Relevant token.** The relevant token is the **earlier token** **_j_** whose key matches the query, so its information is what token _i_ needs. The token whose query is being used is the one doing the looking. It is not the relevant one. 

**Weight.** The scores for token _i_ are turned into weights with softmax: 

```
w_{ij} = \frac{e^{s_{ij}}}{\sum_{j} e^{s_{ij}}}
```

All of token _i_ ’s weights add up to 1 (100%). Then the output for token _i_ is a mix of the value vectors: 

```
\text{out}_i = \sum_{j} w_{ij} \, v_j
```

Page 1 of 4 

2. Attention degradation 

So “weight on a token” means **how much of that token’s value vector ends up in token** **_i_ ’s output** . 

**The important part.** Token _j_ ’s raw score depends only on q_i and k_j. The other keys don’t change it. But every key adds a term to the sum under the division, so every other token changes the relevant token’s **weight** . This is what “relative to all the others” means, and it is the whole cause of attention degradation. 

## Example: “money bank grows with time” 

The numbers below are invented to show the shape of the effect. Real scores are not this clean. 

Take the sentence “money bank grows with time”. Let token _i_ = **bank** . The word “bank” alone is ambiguous (a bank for money, or a river bank), so its output needs information from “money”. Because of the causal mask, “bank” can see only “money” and itself. 

|Key token|Score q_bank · k_j|e^score|Weight|
|---|---|---|---|
|money|5|148|148 / 149 ≈ 99.3%|
|bank|0|1|1 / 149 ≈ 0.7%|



Give the values tiny made-up vectors: v_money = [1, 0] and v_bank = [0, 1]. Then: out_bank = 0.993 × [1, 0] + 0.007 × [0, 1] ≈ [0.993, 0.007] 

The output of “bank” is almost entirely “money”’s information. That is how the model can lean toward the financial meaning. 

### Same sentence, 10,000 unrelated tokens in between 

Now put 10,000 unrelated tokens between “money” and “bank”. To keep it simple, assume each unrelated token gets score 0 with the query of “bank”, so each contributes e^0 = 1 to the sum. 

|Key tokens|e^score|Total|
|---|---|---|
|money|148|148|
|bank (itself)|1|1|



Page 2 of 4 

2. Attention degradation 

|Key tokens|e^score|Total|
|---|---|---|
|10,000 unrelated tokens|1 each|10,000|



The sum is 10,149, so the weight on “money” is 148 / 10,149 ≈ **1.5%** . About 98.5% of the weight now goes to unrelated tokens, so the output of “bank” is mostly a mix of their value vectors. 

The score of “money” is still 5. It is still in the context. Its influence on the output is what shrank. 

The same calculation with different numbers of competing tokens: 

|Other tokens|Weight on the relevant token (score 5)|
|---|---|
|100|148 / 248 ≈ 60%|
|1,000|148 / 1,148 ≈ 13%|
|10,000|148 / 10,148 ≈ 1.5%|



Same relevant token, same score. Only the number of competitors changed. 

## How the model can fight this: sharper scores 

To keep “money” influential, the model needs a **larger q·k** for that pair. With a score of 12 instead of 5 (e^12 ≈ 162,755), the weight with the same 10,000 unrelated tokens becomes: 162,755 / (162,755 + 10,001) ≈ 94% 

So the model can compensate by making relevant pairs score much higher than irrelevant ones. That is learned during training. The harder case is long sequences: the model has to pick the right pair out of thousands of candidates, give it a large score, and keep every other score low. 

## A second cause: position 

For the model to know that “money” is 10,000 tokens back, position is encoded into the q and k calculations. Models are mostly trained on sequences shorter than their maximum window, so very large distances are rare in training. Handling them reliably needs extra 

Page 3 of 4 

2. Attention degradation 

long-context training. This is separate from the softmax effect above, and it is why quality can differ across lengths even for the same model. 

## The impact 

- Quality tends to fall gradually with length, not at a cliff. 

- Simple lookups tend to degrade least. Tasks that need several pieces combined, or fine detail, tend to degrade most. 

- This is a tendency, not a guarantee. A model has many layers and many heads, and different heads can compensate for each other. 

## Takeaways 

- Score = q·k for one pair: a query token and an earlier token. 

- The relevant token is an earlier token whose key matches the query. 

- Weight = that token’s share after softmax, relative to all the other tokens. 

- More competing tokens means a smaller share, unless the model learned to give the relevant token a much higher score. 

- Being in the context is not the same as being used. A token can be fully visible and still have almost no influence on the output. 

Next in the series: lost in the middle, where the position of a fact changes how well it is used. 

Page 4 of 4 


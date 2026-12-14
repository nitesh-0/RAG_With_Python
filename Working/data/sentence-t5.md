# **Sentence-T5: Scalable Sentence Encoders from Pre-trained Text-to-Text Models** 

**Jianmo Ni, Gustavo Hernández Ábrego, Noah Constant, Ji Ma, Keith B. Hall, Daniel Cer, Yinfei Yang** Google Research 

Mountain View, CA 

## **Abstract** 

We provide the first exploration of sentence embeddings from text-to-text transformers (T5). Sentence embeddings are broadly useful for language processing tasks. While T5 achieves impressive performance on language tasks cast as sequence-to-sequence mapping problems, it is unclear how to produce sentence embeddings from encoder-decoder models. We investigate three methods for extracting T5 sentence embeddings: two utilize only the T5 encoder and one uses the full T5 encoder-decoder model. To support our investigation, we establish a new sentence representation transfer benchmark, SentGLUE, which extends the SentEval toolkit to nine tasks from the GLUE benchmark (Wang et al., 2018). Our encoder-only models outperforms SentenceBERT (Reimers and Gurevych, 2019) and SimCSE (Gao et al., 2021) sentence embeddings on both SentEval and SentGLUE transfer tasks, including semantic textual similarity (STS). Scaling up T5 from millions to billions of parameters is found to produce consistent further improvements. Finally, our encoderdecoder method achieves a new state-of-theart on STS when using sentence embeddings.<sup>1</sup> 

## **1 Introduction** 

Sentence embeddings providing compact meaning representations that are broadly useful for a variety of language processing tasks include classification, question-answering, semantic retrieval, bitext mining, and semantic similarity tasks. Sentence embedding models have been trained using a variety of methods including: supervised tasks such as natural language inference (Conneau et al., 2017; Gao et al., 2021) or with semi-structured data such as question-answer pairs (Cer et al., 2018); translation pairs (Yang et al., 2020a; Feng et al., 2020); paraphrasing pairs (Wieting et al., 2016) 

> 1Our models are released at https://tfhub.dev/ google/collections/sentence-t5/1. 



<!-- Start of picture text -->
= ‘SimCSE-ROBERTa (NL) —¥ STS.Enc (Comm. QA + NLD<br>eH ST5:Ene NL Se sr5-EneDec NLD<br>92 a6<br>= Ta | Bas<br>3 90 SoaAK<br>2 os B24<br>°7 res 0 nata 10" 70<br><!-- End of picture text -->

Figure 1: Scaling up our ST5 model size improves performance on SentEval (left) and STS (right). 

||Transfer|STS|
|---|---|---|
|ST5-EncDec (11B params)|90.46|84.94|
|ST5-Enc(11Bparams)|**91.63**<br>|**84.96**|
|SimCSE-RoBERTa (large) (Gao et al.,2021)|90.23<sup>2</sup>|83.76|
|SBERT (large) (Reimers and Gurevych,2019)|87.69|76.55|
|USE (Cer et al.,2018)|85.10|71.22|
|InferSent (Conneau et al.,2017)|85.59|65.01|



Table 1: ST5 versus notable sentence embedding models on SentEval tasks. The reported numbers are the average of transfer tasks and STS tasks 

and adjacent sentence pairs (Kiros et al., 2015; Logeswaran and Lee, 2018). Recent work has shown that scaling up model parameters and leveraging pre-trained models (Devlin et al., 2019; Liu et al., 2019) are two effective approaches to improve performance (Reimers and Gurevych, 2019, 2020; Yang et al., 2020b; Gao et al., 2021). 

We explore sentence embeddings from a new family of pre-trained models: Text-to-Text Transfer Transformer (T5) (Raffel et al., 2020). Unlike encoder-only models, which use a transformer encoder to predict random masked tokens, T5 uses an encoder-decoder architecture and a generative span corruption pre-training task. T5 models can be scaled up to hundreds of billions of parameters (Fedus et al., 2021) and have achieved state-of-the- 

> 2SimCSE-RoBERTa achieves the best performance on transfer tasks by adding an additional masked language model loss during training while ST5 and other models don’t. 



<!-- Start of picture text -->
y1 y2 y3 ・<br>x1 x2 x3 x4<br>x1 x2 x3 x4<br>(b) ST5 Encoder-only<br>(a) T5 Encoder-Decoder<br>(ST5-Enc) first<br>Decoder<br>Encoder<br>Encoder<br><!-- End of picture text -->



<!-- Start of picture text -->
x1 x2 x3 x4 x1 x2 x3 x4<br>(c) ST5 Encoder-only<br>(d) ST5 Encoder-Decoder<br>(ST5-Enc) mean<br>(ST5-EncDec) first<br>Decoder<br>Encoder Encoder<br><!-- End of picture text -->

Figure 2: Architecture diagrams for T5 and three ST5 variants to extract sentence representations from T5. 

art performance on a broad range of NLP tasks including GLUE (Wang et al., 2018) and SuperGLUE (Wang et al., 2019). However, it is difficult to efficiently apply T5 to some tasks such as retrieval or clustering. To score retrieval candidates, T5 would need to perform full inference with crossattention on each query-candidate pair. In contrast, sentence embeddings allow for efficient retrieval and clustering (Gillick et al., 2018; Reimers and Gurevych, 2019; Yang et al., 2020a). 

As shown in fig. 2, we explore three ways of turning a pre-trained T5 encoder-decoder model into a sentence embedding model: (i) using the first token representation of the encoder; (ii) averaging all token representations from the encoder; (iii) using the first token representation from the decoder. We evaluate the quality of the resulting sentence embeddings on sentence transfer tasks using SentEval (Conneau and Kiela, 2018) and on semantic textual similarity (Agirre et al., 2012, 2013, 2014, 2015, 2016; Cer et al., 2017). We contrast raw representations from pre-trained T5 models with those learned through fine-tuning on natural language inference (NLI) and Retrieval QuestionAnswering (ReQA) (Ahmad et al., 2019) using dual encoders and contrastive learning (Conneau et al., 2017; Cer et al., 2018; Yang et al., 2018; Gao et al., 2021). We introduce a multi-stage contrastive learning recipe involving fine-tuning first on ReQA and then on NLI. Finally, we investigate scaling our T5 sentence embedding model up to 11B parameters. As shown in fig. 1, transfer tasks and STS both improve with increased model capacity. 

To our knowledge, we are the first to study using large-scale pre-trained text-to-text models for sentence representation learning and to scale sentence embedding models up to 11 billion parameters. We summarize our contributions as follows: 

(i) even without fine-tuning, encoder-only ST5 models perform well on sentence transfer tasks, outperforming state-of-the-art fine-tuned models such as SimBERT and SimRoBERTa (Gao et al., 2021); (ii) encoder-decoder sentence embedding models achieve strong performance on STS, establishing a new state-of-the-art on sentence embedding based STS; (iii) contrastive learning is effective for fine-tuning sentence encoders from T5-style pre-trained models, particularly using our proposed two-stage contrastive learning approach; (iv) training ST5 longer and with more data using a contrastive loss leads to consistent improvement on both sentence transfer and STS tasks; (v) creating a new sentence representation transfer benchmark ‘SentGLUE’ which extends the sentence evaluation toolkit (Conneau and Kiela, 2018) to nine tasks from GLUE (Wang et al., 2018) benchmark and evaluating ST5 and other state-of-the-art models on SentGLUE to compare their transfer performance on these challenging tasks. We name our model _Sentence T5 (ST5)_ . 

## **2 Text-to-Text Transfer Transformers (T5)** 

Text-to-Text transfer transformers (T5) (Raffel et al., 2020) are gaining popularity due to their competitive performance and ease of use in solving a variety of tasks as simple text-to-text mapping problems. As shown in fig. 2a, T5 consists of an encoder-decoder transformer model (Vaswani et al., 2017) pre-trained on an unsupervised span corruption task. Though T5 has been successfully applied to numerous NLP tasks, how to extract high quality text representations from T5 remains unexplored. 

## **3 Sentence T5** 

### **3.1 Model Architecture** 

In this work we explore three strategies to extract sentence representations from T5, as shown in figs. 2b to 2d: 

- **Encoder-only first** (ST5-Enc first): The encoder output of the first token is taken as the sentence embedding. 

- **Encoder-only mean** (ST5-Enc mean): The sentence embedding is defined as the average of the encoder outputs across all input tokens. 

- **Encoder-Decoder first** (ST5-EncDec first): The first decoder output is taken as the sentence embedding. To obtain the decoder output, the input text is fed into the encoder, and the standard “start” symbol is fed as the first decoder input. 

The first two are pooling strategies widely used in encoder-only pre-trained models such as BERT. Unlike BERT models, T5 models do not have a CLS token at the beginning of each sentence. For T5 encoder-decoder models, we assume the decoder is aware of the semantics of the entire input sentence when generating its first token prediction; and if so, the first decoder output embeddings (i.e. input to the softmax layer) might naturally capture the sentence semantics. 

For sentence encoder training, we adopt a _dual encoder_ architecture (Gillick et al., 2018; Cer et al., 2018; Reimers and Gurevych, 2019). As shown in fig. 3, this architecture consists of two sharedweight transformer modules that encode the inputs. The transformer module can be either an encoderonly or encoder-decoder architecture. In our experiments, we initialize the transformer modules from the pre-trained T5 models. After each module computes a fixed-length representation for its input sentence, a projection layer and L2 normalization are applied to the resulting embeddings. The projection layer transforms the output to a configurable fixed dimensionality (i.e. the sentence embedding size). The embeddings from paired encoding towers can be scored for similarity tasks using a dotproduct<sup>3</sup> or provide as input to additional layers layers for pairwise classification tasks (e.g., NLI). 

> 3Since L2 normalization is applied to the output of each tower, the dot-product between the embeddings will produce their cosine similarity. 



<!-- Start of picture text -->
Loss<br>Embedding 1 Embedding 2<br>Projection & Norm Projection & Norm<br>Transformer Encoder  Transformer Encoder<br>(optional Decoder) (optional Decoder)<br>Sentence 1 Sentence 2<br><!-- End of picture text -->

Figure 3: Architecture of the dual encoder model. 

### **3.2 Contrastive Learning** 

Applying contrastive learning to sentence embeddings improves the uniformity of the embeddings space, leading to better performance on downstream tasks such as STS (Gao et al., 2021). We apply contrastive learning to fine-tune the T5 sentence representations.<sup>4</sup> 

### **3.2.1 Contrastive Loss** 

Using a contrastive loss to train a sentence encoder requires paired examples _D_ = _{_ ( _vi, vi_<sup>+)</sup><sup>_}_as a train-</sup> ing set, where _vi_ is an input sentence and _vi_<sup>+is a</sup> related sentence (e.g., that is semantically close). During training, _vi_<sup>+is considered as a positive ex-</sup> ample for _vi_ and all other examples in the batch are considered as negatives. The model should learn to pull the positive example closer to the input example while pushing away the negatives. We operationalize our contrastive loss using an in-batch sampled softmax (Henderson et al., 2017): 



<!-- Start of picture text -->
e sim( vi,v i +) /τ<br>L  = (1)<br>j ) /τ ,<br>� j∈B e sim( vi,v +<br><!-- End of picture text -->

The similarity scoring function is _sim_ . _B_ is a minibatch of examples and _τ_ is the softmax temperature. When additional negatives _vj_<sup>_−_are provided for in-</sup> put example _v_ , the loss can be computed as: 



<!-- Start of picture text -->
e sim( vi,v i +) /τ<br>L  = (2)<br>� j∈B e sim( vi,v j +) /τ +  e sim( vi,v j − ) /τ .<br><!-- End of picture text -->

> 4In preliminary experiments, we also explored fine-tuning with the classification loss used in InferSent (Conneau et al., 2017) and Sentence-BERT (Reimers and Gurevych, 2019). However we found fine-tuning for classification on an NLI dataset is inferior to contrastive learning as reported in (Gao et al., 2021) 

### **3.3 Two-stage Training** 

To investigate the effect of additional training data, we explore two-stage training: (i) first training on mined question-answering data from Community QA sites; (ii) then, fine-tune the model on sentence pairs with human annotated NLI labels. 

## **4 Experimental Setup** 

### **4.1 Training Corpus** 

For two-stage training, we use two datasets: one is collected from web forums while the other is from the Stanford Natural Language Inference (SNLI) dataset (Bowman et al., 2015). For the first stage and similar to Cer et al. (2018), we collect 2 Billion question-answers pairs from community QA websites. During training, the associated answer is considered as the positive example for each input question. For the second stage, we utilize the contrastive version of the NLI dataset (Gao et al., 2021) containing 275K examples, where the positives are the ‘entailment’ hypothesis and premise pairs while the negatives are the ‘contradict’ pairs. 

### **4.2 Evaluation** 

We evaluate using SentEval, which includes 7 transfer and 7 STS tasks (Conneau and Kiela, 2018). For the transfer tasks, sentence embeddings are evaluated by how well they perform as features for a linear classification model. For STS, embeddings are evaluated by how well their cosine similarities correlate with human annotated similiarity scores.<sup>5</sup> 

### **4.3 Configurations** 

Our models are implemented using JAX<sup>6</sup> and trained on Cloud TPU-v8. We initialize the dual encoder modules from public T5 checkpoints<sup>7</sup> . During training, we use Adafactor (Shazeer and Stern, 2018) as the optimizer and set the learning rate to 0.001. Linear decay is applied after 10% of the total number of training steps, reducing the learning rate to 0 by the end of training. To finetune on NLI we use a batch size of 512, while for the Community QA dataset the batch size is 2048. We use a softmax temperature _τ_ of 0.01. 

> 5Following SimCSE (Gao et al., 2021), we report Spearman’s correlation for the ‘all’ setting for all STS tasks which aggregates the data across different subsets. 

> 6https://github.com/google/jax 

> 7https://github.com/google-research/ 

> text-to-text-transfer-transformer 

## **5 Experimental Goals** 

Our experiments aim to answer the following: 

- Q1: What is the best way to extract sentence representations from T5? 

- Q2: How well do raw T5 sentence embeddings perform on downstream tasks? 

- Q3: How much do contrastive sentence embedding tasks (e.g., NLI, QA) improve the T5 sentence embeddings. 

- Q4: Can we benefit from scaling up model capacity for better sentence representations? 

With these goals, we study transfer and STS performance of T5 sentence embeddings using a variety of model and training configurations, comparing ST5 to state-of-the-art methods including SBERT/SRoBERTa (Reimers and Gurevych, 2019) and SimCSE (Gao et al., 2021). 

## **6 Results** 

Table 2 and 3 provide performance on transfer and STS tasks, respectively. We compare ST5 models with two types of baselines: (ii) a model that extracts sentence embeddings from a pre-trained BERT model, listed in rows 1–2 of each table; (ii) the current state-of-the-art sentence embedding models fine-tuned from BERT or RoBERTa, listed in rows 6–8 of each table. 

### **6.1 Results for Raw T5 Sentence Embeddings** 

We first evaluate the T5 sentence embeddings without fine-tuning. We evaluate all three strategies from section 3.1: (i) Encoder-only first token, (ii) Encoder-only mean, and (iii) Encoder-decoder start token. For all experiments, we use the encoder or decoder outputs from the T5 transformer directly, without doing any projection. This enables us to fully leverage the embedding capacity from the pre-trained models. 

**Transfer tasks** Results for ST5 models using raw embeddings on transfer tasks are shown in rows 3–5 of table 2. Unlike BERT, T5’s first token (either for encoder or decoder) is not reserved for a special placeholder (i.e. CLS) and there are no specific pre-training tasks using the first token’s embeddings. Therefore, it is unlikely that without additional fine-tuning the first token’s representation would capture the semantics of the whole 

|**Model**|**Fine-tune data**|**MR**|**CR**|**SUBJ**|**MPQA**|**SST**|**TREC**|**MRPC**|**Avg**|
|---|---|---|---|---|---|---|---|---|---|
|BERT (CLS-vector)<br>|N/A|78.68|84.85|94.21|88.23|84.13|91.4|71.13|84.66|
|BERT (mean) <sup>_♣_</sup>|N/A|78.66|86.25|94.37|88.66|84.40|92.80|69.45|84.94|
|ST5-Enc first|N/A|76.90|86.38|90.93|88.68|80.01|94.40|66.38|83.38|
|ST5-Enc mean|N/A|**86.56**|**91.31**|**96.01**|**90.57**|**90.77**|**94.60**|**72.93**|**88.96**|
|ST5-EncDec first|N/A|79.96|77.93|91.02|84.66|86.27|84.00|68.00|81.69|
|SBERT-NLI <sup>_♣_</sup><br>|NLI+MNLI|83.64|89.43|94.39|89.86|88.96|89.60|76.00|87.41|
|SimCSE-BERT <sup>_♣_</sup><br>|NLI|82.69|89.25|94.81|89.59|87.31|88.40|73.51|86.51|
|SimCSE-RoBERTa <sup>_♣_</sup>|NLI|84.92|92.00|94.11|89.82|91.27|88.80|75.65|88.08|
|ST5-Enc mean|NLI|86.17|91.71|94.70|90.90|90.44|90.00|**76.70**|88.66|
|ST5-EncDec first|NLI|**86.22**|91.60|94.05|90.93|90.72|92.60|76.06|88.88|
|ST5-Enc mean|CommQA+NLI|85.75|92.08|94.58|**90.95**|91.76|**96.40**|75.19|89.53|
|ST5-Enc-1.1 mean|CommQA+NLI|86.12|**92.50**|**94.73**|90.59|**92.15**|95.80|76.52|**89.77**|



Table 2: Performance on transfer tasks on the SentEval benchmark. All models are using the **Base** architecture. _♣_ results are from (Gao et al., 2021). For all tasks, a logistic regression classifier is trained using the sentence embeddings as features and the classification accuracy on test sets are reported. 

|**Model**|**Fine-tune data**|**STS12**|**STS13**|**STS14**|**STS15**|**STS16**|**STSb**|**SICK-R**|**Avg**|
|---|---|---|---|---|---|---|---|---|---|
|BERT (CLS-vector)|N/A|20.16|30.01|20.09|36.88|38.08|16.50|42.63|29.19|
|BERT (mean) <sup>_♣_</sup>|N/A|**38.78**|**57.98**|**57.98**|63.15|61.06|46.35|58.40|54.81|
|ST5-Enc first|N/A|17.50|6.35|-20.70|2.29|21.87|16.71|28.60|10.37|
|ST5-Enc mean|N/A|37.78|56.83|49.37|**65.48**|**64.68**|**57.51**|**60.11**|**55.97**|
|ST5-EncDec first|N/A|10.91|29.59|14.90|28.91|30.61|9.45|39.31|23.38|
|SBERT-NLI <sup>_♣_</sup>|NLI+MNLI|70.97|76.53|73.19|79.09|74.30|77.03|72.91|74.89|
|SimCSE-BERT <sup>_♣_</sup><br>|NLI|75.30|84.67|80.19|85.40|80.82|84.25|80.39|81.57|
|SimCSE-RoBERTa <sup>_♣_</sup>|NLI|76.53|85.21|80.95|86.03|82.57|85.83|80.50|82.52|
|ST5-Enc mean|NLI|77.37|83.65|80.41|86.04|81.70|84.49|79.79|81.92|
|ST5-EncDec first|NLI|77.90|85.62|**82.24**|86.81|82.13|84.98|79.97|82.81|
|ST5-Enc mean|CommQA+NLI|**78.05**|**85.84**|82.19|**87.46**|**84.03**|**86.04**|79.75|**83.34**|
|ST5-Enc-1.1 mean|CommQA+NLI|77.58|85.12|81.46|87.14|82.89|85.82|**80.18**|82.88|



Table 3: Spearman’s correlation coefficient ( _×_ 100) on STS tasks on the SentEval benchmark. All models are using the **Base** architecture.<sup>_♣_</sup> results are from (Gao et al., 2021). 

sentence. Indeed, our experiments show the first token’s representation from encoder or decoder are much worse on all SentEval tasks compared to the mean pooling of the encoder-only model. 

When mean pooling is applied to the T5’s encoder outputs, it greatly outperforms the average embeddings of BERT. Notably, even without fine-tuning, the average embeddings of the T5’s encoder-only outputs outperforms SimCSERoBERTa, which is fine-tuned on NLI dataset. This may be due to the fact that T5 is trained on more data. The original T5 models also included downstream tasks (e.g. GLUE, SuperGLUE) during pretraining, and this multi-task setting may improve transfer performance. However we note that there are only two SentEval tasks (SST and MRPC) included in GLUE while the other five tasks are not. As shown in table 2, we observe significant improvements on the five tasks that are not included. 

**STS tasks** In contrast, we observe weak results on STS tasks using raw T5 sentence embeddings 

as shown in rows 3–5 of table 3. The mean pooling of T5 embeddings achieves an average STS score of 55.97, slightly better than BERT mean pooling but still worse than models fine-tuned on supervised tasks. This is similar to findings about the _anisotropy_ phenomenon of contextual embeddings from other pre-trained language models such as BERT, RoBERTa (Ethayarajh, 2019; Gao et al., 2021). Embedding collapse prevents the model from performing well on distance-related metrics. 

### **6.2 Results for Fine-Tuning T5 Sentence Embeddings** 

We next evaluate ST5 models that are fine-tuned on NLI tasks using our contrastive loss, starting from pre-trained T5 models. 

Given that mean pooling performs much better than the first token when using encoder only, we opt to discard the first token model when fine-tuning ST5 models. The last three rows of table 2 show that the transfer performance of ST5 models is very consistent across different embedding extracting 

strategies after fine-tuning. The best fine-tuned model is 0.57 better than the best raw T5 sentence embeddings. 

In table 3, we see that fine-tuning on the NLI dataset significantly improves the STS task performance of ST5 compared to that without fine-tuning. This supports the claim that contrastive learning is effective to mitigate embedding collapse for T5style models. 

To investigate the impact of additional training data on contrastive learning, we experiment with the ST5 models first trained on Community QA and then fine-tuned on NLI. As shown in tables 2 and 3, fine-tuning on an additional dataset brings a large performance boost for both transfer and STS tasks. This suggests that we may be able to improve sentence embedding quality further through the mining of additional semi-structured data for continued contrastive learning. 

To exclude the effect of mixing in downstream tasks, we also trained a ST5 variant based on the T5 1.1 model which only pre-trained on the C4 dataset (Raffel et al., 2020). As shown on the last row of table 2 and table 3, it achieves comparable performance to the original T5 model, outperforming on most tasks but under-performing on STS. 

### **6.3 Encoder-only vs. Encoder-decoder** 

In this section, we compare the performance of two architectures: encoder-only and encoder-decoder. 

**Better generalizability for T5’s encoder** In table 2, we saw that the encoder-only Base model performs on-par with the encoder-decoder model on transfer tasks. When we scale the ST5 model up from Base to Large, 3B and 11B, the encoder-only models’ performance on transfer tasks consistently outperforms the encoder-decoder models as shown in table 5. This shows that building ST5 on top of the T5’s encoder gives strong transfer performance. 

Recently, Chung et al. (2021) have shown that larger output embeddings (i.e. larger embedding size) effectively prevent the encoder from overspecializing to the pre-training task, thus making the encoder’s representations more general and more transferable. We hypothesize that the decoder in the encoder-decoder architecture can improve the generalizability of the encoder’s representation in a similar fashion, as the decoder focuses on optimizing for specific tasks. 

**Effectiveness of the decoder** In the last two rows of table 3, we observe that the encoder- 

|Model<br># of params|Base|Large|3B|11B|
|---|---|---|---|---|
|ST5-Enc|110M|335M|1.24B|4.8B|
|ST5-EncDec|220M|770M|3B|11B|



Table 4: Number of parameters for different models. 

decoder architecture outperforms encoder-only models for all STS tasks. As we scale up the ST5 model, we also observe improvement on STS tasks. As shown in table 5, the ST5 encoder-decoder Large model outperforms the state-of-the-art model SimCSE-RoBERTa Large, improving the Spearman’s correlation score from 83.76 to 84.11. 

One explanation is that the additional parameters from the decoder are helpful for improving textual similarity tasks. Another possibility is that the decoder architecture itself helps to improve the sentence embedding quality. As shown in fig. 2d, the decoder can be considered as an additional attention pooling layer on top of the encoder outputs. As the decoder’s weights are lifted from the pretrained T5 model, the decoder might learn a better way to add attention pooling over the encoder outputs than mean pooling. 

## **7 Scaling up Sentence T5** 

We leverage the existing checkpoints from large T5 models to study the effect of scaling sentence encoders. The parameters of the T5 models are listed in table 4. Note however that ST5-EncDec doesn’t fully leverage the model parameters; the decoder’s learned self-attention is effectively ignored as only the start token is fed into the decoder. 

### **7.1 Effect on Directly Using T5 Embeddings** 

As shown in table 5, the performance on the transfer tasks of directly using T5 embeddings consistently improves as T5 scales up. This corroborates that large pre-trained models can improve transfer performance of sentence embeddings. 

On the other hand, increasing the model capacity alone is not enough to mitigate the embedding collapse. Even the embeddings from the T5 11B model still do worse on STS tasks than fine-tuned models. One reason is that the pre-training snap corruption task of T5 does not require the model to avoid anisotropy (e.g., by using a contrastive loss or regularization). This highlights the importance of choosing fine-tuning tasks that are aligned to the goal of similarity/retrieval performance. 

|**Model**|**Fine-tune data**|**MR**|**CR**|**SUBJ**|**MPQA**|**SST**|**TREC**|**MRPC**|**Avg**|
|---|---|---|---|---|---|---|---|---|---|
|ST5-Enc mean (Large)|N/A|89.13|92.69|97.06|**90.70**|92.92|93.60|73.74|89.98|
|ST5-Enc mean (3B)|N/A|90.35|92.77|97.43|90.15|93.85|**95.60**|72.70|90.41|
|ST5-Enc mean(11B)|N/A|**91.15**|**93.33**|**97.55**|90.20|**94.07**|94.40|**74.26**|**90.71**|
|SBERT-NLI Large <sup>_♣_</sup><br>|NLI+MNLI|84.88|90.07|94.52|90.33|90.66|87.40|75.94|87.69|
|SimCSE-RoBERTa Large <sup>_♣_</sup>|NLI|88.12|92.37|95.11|90.49|92.75|91.80|76.64|89.61|
|ST5-Enc mean (Large)|NLI|88.82|93.43|95.73|**91.75**|93.08|94.00|76.35|90.45|
|ST5-EncDec first (Large)|NLI|87.63|92.85|94.32|91.37|91.98|93.00|76.99|89.73|
|ST5-Enc mean (3B)|NLI|89.92|93.27|96.19|91.54|94.18|94.20|76.87|90.88|
|ST5-EncDec first (3B)|NLI|87.83|92.85|94.75|91.01|93.14|93.60|78.26|90.21|
|i<br>ST5-Enc mean (11B)|NLI|90.13|93.85|96.02|91.39|93.96|95.20|76.99|91.08|
|ST5-EncDec first (11B)|NLI|90.00|93.94|95.01|91.53|93.85|92.20|76.70|90.46|
|i<br>ST5-Enc mean (Large)|CommQA+NLI|88.89|93.46|95.38|91.50|94.23|96.20|77.10|90.97|
|<br>ST5-Enc mean (3B)|CommQA+NLI|89.94|94.09|95.85|91.58|94.84|**96.20**|77.86|91.48|
|ST5-Enc mean (11B)|CommQA+NLI|**90.83**|**94.44**|**96.33**|91.68|**94.84**|95.40|**77.91**|**91.63**|
|**Model**|**Fine-tune data**|**STS12**|**STS13**|**STS14**|**STS15**|**STS16**|**STSb**|**SICK-R**|**Avg**|
|ST5-Enc mean (Large)|N/A|28.01|52.60|41.35|61.28|63.58|56.31|59.48|51.80|
|ST5-Enc mean (3B)|N/A|24.89|51.49|41.09|61.37|64.51|52.57|59.99|50.85|
|<br>ST5-Enc mean(11B)|N/A|**34.97**|**60.19**|**47.59**|**66.40**|**70.62**|**62.83**|**63.57**|**58.02**|
|SBERT-NLI Large <sup>_♣_</sup>|NLI+MNLI|72.27|78.46|74.90|80.99|76.25|79.23|73.75|76.55|
|SimCSE-RoBERTa Large <sup>_♣_</sup>|NLI|77.46|87.27|82.36|86.66|83.93|86.70|81.95|83.76|
|ST5-Enc mean (Large)|NLI|76.52|85.75|81.01|87.13|83.26|85.45|79.85|82.71|
|ST5-EncDec first (Large)|NLI|79.15|87.42|83.61|87.64|83.92|86.35|80.64|84.11|
|i<br>ST5-Enc mean (3B)|NLI|77.13|86.73|82.53|87.36|84.51|85.71|**81.39**|83.62|
|ST5-EncDec first (3B)|NLI|79.24|87.80|83.95|87.75|84.60|86.62|80.91|84.41|
|ST5-Enc mean (11B)|NLI|77.42|87.50|82.51|87.47|84.88|85.61|80.77|83.74|
|ST5-EncDec first (11B)|NLI|**80.11**|88.78|84.33|88.36|**85.55**|**86.82**|80.60|84.94|
|ST5-Enc mean (Large)|CommQA+NLI|79.10|87.32|83.17|88.27|84.36|86.73|79.84|84.11|
|ST5-Enc mean (3B)|CommQA+NLI|79.02|**88.80**|84.33|**88.89**|85.31|86.25|79.51|84.59|
|ST5-Enc mean (11B)|CommQA+NLI|80.10|88.75|**84.70**|88.86|85.17|86.77|80.39|**84.96**|



Table 5: Comparisons of models’ performance on SentEval benchmark when scaling up model size.<sup>_♣_</sup> results are from (Gao et al., 2021). The first set of results are for the transfer task; the second set are for the similarity task. 

### **7.2 Improving the ST5 Fine-tuning** measure the quality of the sentence embeddings: 

As shown in table 5, we find that scaling up model capacity leads to consistently better performance on all downstream tasks. For the ST5 11B model, the encoder-only model achieves an average score of 91.08 for transfer tasks which is better than 90.45 from the ST5 Large model; while the encoderdecoder model pushes the STS score to 84.94 that also outperforms the ST5 Large model. This inspires us to explore even larger model sizes to achieve better sentence embedding quality. 

For STS tasks, we observe that the gain from increasing model size from 3B to 11B is smaller than that from Large to 3B. This might be due to the fact that the embedding sizes are fixed for all models in our experiments. One potential exploration is to increase the sentence embedding size for larger models to fully leverage the model capacity. 

We further compute the alignment loss and uniformity loss as defined in Wang and Isola (2020) to 



<!-- Start of picture text -->
L align =  − E ∥f ( v )  − f ( v + ) ∥ (3)<br>v,v + ∼ppos<br>L uniform = log E e − 2 ∥f ( v ) −f ( w ) ∥ , (4)<br>v,w i.i.d ∼ p data<br><!-- End of picture text -->

where _ppos_ is all positive data and _pdata_ is the data distribution. _L_ align denotes the expected distance between embeddings of the positive pairs of data, while _L_ uniform indicates how uniformly the embeddings are distributed. For both losses, lower numbers indicate better performance. As shown in fig. 4, when models scale up, both the encoder and encoder-decoder models decrease the uniformity loss with only a slight increase in alignment loss. 

We seek to investigate whether the effects of larger model size and more training data are additive for better sentence embeddings. As shown in the last two rows of table 5, when scaling up to Large and 3B parameters, ST5 further improves on downstream tasks by training on the Community QA dataset in addition to NLI. 

|Model|Sent. Embed. Fine-tuning|Score|CoLA|SST-2|MRPC|STS-B|QQP|MNLI-m|MNLI-mm|QNLI|RTE|
|---|---|---|---|---|---|---|---|---|---|---|---|
|InferSent (Wang et al.,2018)<br>|NLI|66.71|8.60|83.90|76.50|80.20|81.70|67.80|-|63.50|71.50|
|SBERT (RoBERTa Base) <sup>_♣_</sup>|NLI+MNLI|73.40|21.22|90.83|73.34|74.08|80.75|77.21|78.13|73.92|57.76|
|SBERT (RoBERTa Large) <sup>_♣_</sup>|NLI+MNLI|75.81|20.69|93.00|73.39|76.26|82.26|79.46|80.18|75.80|60.65|
|SimCSE (RoBERTa Base) <sup>_♣_</sup>|NLI|77.05|35.87|90.71|76.47|83.93|81.39|70.74|72.05|76.30|60.29|
|SimCSE (RoBERTa Large) <sup>_♣_</sup>|NLI|76.23|40.11|93.23|70.23|81.45|84.45|73.44|73.56|75.95|60.65|
|ST5 Enc (Base)|CommQA+NLI|76.89|22.73|91.40|76.88|86.58|84.55|69.73|70.00|79.54|61.73|
|ST5 Enc (Large)|CommQA+NLI|78.52|29.46|93.92|77.26|86.07|85.32|72.20|72.44|79.64|**66.43**|
|ST5 Enc (3B)|CommQA+NLI|79.06|34.78|94.95|**78.71**|85.84|85.78|72.38|73.10|79.70|66.06|
|ST5 Enc (11B)|CommQA+NLI|**80.07**|**43.91**|**95.30**|78.46|**86.54**|**86.21**|**73.46**|**74.42**|**80.12**|66.06|
|ST5 Enc 1.1 (Base)|CommQA+NLI|76.63|21.59|90.60|76.66|86.34|84.53|70.40|70.76|77.92|61.01|
|ST5 Enc-Dec (Base)|NLI|76.37|17.46|90.71|76.44|85.98|82.65|70.49|70.96|76.20|63.18|
|T5 (Base) (Raffel et al.,2020)|-|83.40|53.84|92.68|88.92|88.02|91.56|84.24|84.57|90.48|76.28|



Table 6: Performance on transfer tasks on the Dev set of the GLUE benchmark.<sup>_♣_</sup> denotes that the models are released by HuggingFace. T5 (base) is a cross-attention model and other models are embedding based. 



<!-- Start of picture text -->
Enc-11B<br>Enc-3B<br>Enc-Large Enc-Base<br>EncDec-<br>11B EncDec-<br>3B<br>EncDec-<br>Large EncDec-<br>Scaling up Base<br><!-- End of picture text -->

Figure 4: Alignment and uniformity losses for different model sizes. We consider the test split of the STS-B dataset. _L_ align is calculated considering all pairs with score greater than 4. _L_ uniform is computed using all sentences. The colormap denotes the models’ Spearman’s correlation score. 

## **8 SentGLUE Evaluation** 

In this section we introduce a new sentence representation transfer benchmark – SentGLUE – which extends the sentence evaluation toolkit to nine challenge tasks from GLUE benchmark including: CoLA, SST-2, MRPC, STS-B, QQP, MNLI-m, MNLI-mm, QNLI, RTE<sup>8</sup> . The GLUE benchmark has been widely adopted for measuring language understanding models. GLUE tasks are either single sentence or sentence pair classification (e.g. NLI) or similarity (STS) tasks. The best models on the GLUE leaderboard are fine-tuned crossattention models like BERT or T5. Such models change all the parameters in the underlying model during fine-tuning and for the pairwise tasks they allow for early fusion of input features from both sentences being compared. For SentGLUE, we introduce the constraint that each input needs to 

> 8We found the WNLI task from GLUE benchmark is too challenge for existing sentence embedding models, thus we exclude it in the current version. 

be independently encoded into a fixed embedding space representation that can then be feed to additional layers in order to make a prediction. We believe this best adapts the spirit of the original SentEval benchmark for sentence embeddings to the GLUE benchmark tasks. 

From table 6, ST5-Enc Base outperforms both SBERT-RoBERTa Base and SimCSE-RoBERTa Base on all SentGLUE tasks except CoLA and MNLI.<sup>9</sup> With its increased model capacity, ST5 Enc 11B’s sentence embeddings achieve the best overall performance. Notably, as model size is scaled up, aggregate performance using sentence embeddings approaches that of T5 base. This is remarkable given that T5 base makes use of full crossattention between sentence pairs and adjusts all of the parameters in the model during fine-tuning. 

## **9 Conclusion** 

In this paper, we study effective methods to build T5 sentence encoders (ST5) from pre-trained models. We propose three architectures and a two-stage contrastive learning method to fine-tune ST5. We compare the difference between encoder-only and encoder-decoder architectures as sentence encoders and analyze their performance on downstream tasks. Through extensive experiments on the SentEval benchmark, we show that encoder-only models have strong transfer performance while encoderdecoder models perform better on textual similarity tasks. We also demonstrate the effectiveness of scaling up the model size, which greatly improves sentence embedding quality. These findings suggest that future improvements in scale and quality of pre-trained text-to-text models may translate into further gains for sentence encoder models. 

> 9MNLI-m and MNLI-mm experiments for SBERT RoBERTa Large and SimCSE RoBERTa Base are still running at the time of submission. 

## **Acknowledgments** 

We thank Zora Tung, Daniel Andor, Adam Roberts, Hyung Won Chung, Anselm Levskaya and Livio Baldini Soares for help with the JAX implementation, and Alexis Conneau and Chris Tar for feedback and suggestions. 

## **References** 

- Eneko Agirre, Carmen Banea, Claire Cardie, Daniel Cer, Mona Diab, Aitor Gonzalez-Agirre, Weiwei Guo, Iñigo Lopez-Gazpio, Montse Maritxalar, Rada Mihalcea, German Rigau, Larraitz Uria, and Janyce Wiebe. 2015. SemEval-2015 task 2: Semantic textual similarity, English, Spanish and pilot on interpretability. In _SemEval 2015_ . 

- Eneko Agirre, Carmen Banea, Claire Cardie, Daniel Cer, Mona Diab, Aitor Gonzalez-Agirre, Weiwei Guo, Rada Mihalcea, German Rigau, and Janyce Wiebe. 2014. SemEval-2014 task 10: Multilingual semantic textual similarity. In _SemEval 2014_ . 

- Eneko Agirre, Carmen Banea, Daniel Cer, Mona Diab, Aitor Gonzalez-Agirre, Rada Mihalcea, German Rigau, and Janyce Wiebe. 2016. SemEval-2016 task 1: Semantic textual similarity, monolingual and cross-lingual evaluation. In _SemEval-2016_ . 

- Eneko Agirre, Daniel Cer, Mona Diab, and Aitor Gonzalez-Agirre. 2012. SemEval-2012 task 6: A pilot on semantic textual similarity. In _*SEM 2012/SemEval 2012_ . 

- Eneko Agirre, Daniel Cer, Mona Diab, Aitor GonzalezAgirre, and Weiwei Guo. 2013. *SEM 2013 shared task: Semantic textual similarity. In _*SEM_ . 

- Amin Ahmad, Noah Constant, Yinfei Yang, and Daniel Cer. 2019. ReQA: An evaluation for end-to-end answer retrieval models. In _Workshop on Machine Reading for Question Answering_ . 

- Samuel R. Bowman, Gabor Angeli, Christopher Potts, and Christopher D. Manning. 2015. A large annotated corpus for learning natural language inference. In _EMNLP_ . 

- Daniel Matthew Cer, Mona T. Diab, Eneko Agirre, I. Lopez-Gazpio, and Lucia Specia. 2017. Semeval2017 task 1: Semantic textual similarity multilingual and crosslingual focused evaluation. In _SemEval2016_ . 

- Daniel Matthew Cer, Yinfei Yang, Sheng yi Kong, Nan Hua, Nicole Limtiaco, Rhomni St. John, Noah Constant, Mario Guajardo-Cespedes, Steve Yuan, C. Tar, Yun-Hsuan Sung, B. Strope, and R. Kurzweil. 2018. Universal sentence encoder. In _EMNLP_ . 

- Hyung Won Chung, Thibault Fevry, Henry Tsai, Melvin Johnson, and Sebastian Ruder. 2021. Rethinking embedding coupling in pre-trained language models. In _ICLR_ . 

- Alexis Conneau and Douwe Kiela. 2018. Senteval: An evaluation toolkit for universal sentence representations. In _LREC_ . 

- Alexis Conneau, Douwe Kiela, Holger Schwenk, Loïc Barrault, and Antoine Bordes. 2017. Supervised learning of universal sentence representations from natural language inference data. In _EMNLP_ . 

- Jacob Devlin, Ming-Wei Chang, Kenton Lee, and Kristina Toutanova. 2019. Bert: Pre-training of deep bidirectional transformers for language understanding. In _NAACL_ . 

- Kawin Ethayarajh. 2019. How contextual are contextualized word representations? comparing the geometry of bert, elmo, and gpt-2 embeddings. In _EMNLP_ . 

- W. Fedus, Barret Zoph, and Noam M. Shazeer. 2021. Switch transformers: Scaling to trillion parameter models with simple and efficient sparsity. _ArXiv_ , abs/2101.03961. 

- Fangxiaoyu Feng, Yinfei Yang, Daniel Cer, Naveen Arivazhagan, and Wei Wang. 2020. Languageagnostic BERT sentence embedding. _CoRR_ , abs/2007.01852. 

- Tianyu Gao, Xingcheng Yao, and Danqi Chen. 2021. Simcse: Simple contrastive learning of sentence embeddings. _ArXiv_ , abs/2104.08821. 

- D. Gillick, A. Presta, and Gaurav Singh Tomar. 2018. End-to-end retrieval in continuous space. _ArXiv_ , abs/1811.08008. 

- Matthew Henderson, Rami Al-Rfou, B. Strope, YunHsuan Sung, László Lukács, Ruiqi Guo, Sanjiv Kumar, Balint Miklos, and R. Kurzweil. 2017. Efficient natural language response suggestion for smart reply. _ArXiv_ , abs/1705.00652. 

- Ryan Kiros, Yukun Zhu, R. Salakhutdinov, R. Zemel, R. Urtasun, A. Torralba, and S. Fidler. 2015. Skipthought vectors. In _NIPS_ . 

- Yinhan Liu, Myle Ott, Naman Goyal, Jingfei Du, Mandar Joshi, Danqi Chen, Omer Levy, M. Lewis, Luke Zettlemoyer, and Veselin Stoyanov. 2019. Roberta: A robustly optimized bert pretraining approach. _ArXiv_ , abs/1907.11692. 

- Lajanugen Logeswaran and Honglak Lee. 2018. An efficient framework for learning sentence representations. In _ICLR_ . 

- Colin Raffel, Noam M. Shazeer, Adam Roberts, Katherine Lee, Sharan Narang, Michael Matena, Yanqi Zhou, W. Li, and Peter J. Liu. 2020. Exploring the limits of transfer learning with a unified textto-text transformer. _JMLR_ , 21/140. 

- Nils Reimers and Iryna Gurevych. 2019. Sentencebert: Sentence embeddings using siamese bertnetworks. In _EMNLP/IJCNLP_ . 

- Nils Reimers and Iryna Gurevych. 2020. Making monolingual sentence embeddings multilingual using knowledge distillation. In _EMNLP_ . 

- Noam M. Shazeer and Mitchell Stern. 2018. Adafactor: Adaptive learning rates with sublinear memory cost. In _ICML_ . 

- Ashish Vaswani, Noam M. Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N. Gomez, Lukasz Kaiser, and Illia Polosukhin. 2017. Attention is all you need. In _Neurips_ . 

- Alex Wang, Yada Pruksachatkun, Nikita Nangia, Amanpreet Singh, Julian Michael, Felix Hill, Omer Levy, and Samuel R. Bowman. 2019. Superglue: A stickier benchmark for general-purpose language understanding systems. In _NeurIPS_ . 

We also report the speed on Nvidia Tesla V100 GPU and CPU. The ST5 11B model is able to run on 4 V100 GPUs with sequence length 128 and batch size 1024, achieving an inference speed of 27 examples per second. For CPU, with batch size 512, ST5 11B achieves 0.5 examples per second. 

Although the speed on GPU and CPU are considerably slower than on TPU, the sentence embedding models are much faster than cross-attention based models whose computation time increases quadratically with the number of examples (e.g., clustering 1,000 sentences requires inference over 1 million sentence pairs). 

- Alex Wang, Amanpreet Singh, Julian Michael, Felix Hill, Omer Levy, and Samuel R. Bowman. 2018. Glue: A multi-task benchmark and analysis platform for natural language understanding. In _BlackboxNLP@EMNLP_ . 

- Tongzhou Wang and Phillip Isola. 2020. Understanding contrastive representation learning through alignment and uniformity on the hypersphere. In _ICML_ . 

- John Wieting, Mohit Bansal, Kevin Gimpel, and Karen Livescu. 2016. Towards universal paraphrastic sentence embeddings. _CoRR_ , abs/1511.08198. 

- Yinfei Yang, Daniel Matthew Cer, Amin Ahmad, Mandy Guo, Jax Law, Noah Constant, G. Ábrego, Steve Yuan, C. Tar, Yun-Hsuan Sung, B. Strope, and R. Kurzweil. 2020a. Multilingual universal sentence encoder for semantic retrieval. In _ACL_ . 

- Yinfei Yang, Steve Yuan, Daniel Matthew Cer, Sheng yi Kong, Noah Constant, Petr Pilar, Heming Ge, Yun-Hsuan Sung, B. Strope, and R. Kurzweil. 2018. Learning semantic textual similarity from conversations. In _Rep4NLP@ACL_ . 

- Ziyi Yang, Yinfei Yang, Daniel Cer, Jax Law, and Eric Darve. 2020b. Universal sentence representation learning with conditional masked language model. 

## **A Model Inference** 

We run ST5 encoder-only on different platforms to investigate the computational cost of inference. Figure 5 summarizes the inference speed for different model sizes, sequence length, batch size and platforms. ST5 achieves the fastest inference speed on Cloud TPU-v8. As we increase the batch size, the inference speed can be further improved. For the 11B model, we are able to achieve a speed of 274 examples per second for sequence length 128 and batch size 1024. This shows the feasibility of deploying such large models on TPU hardware. 



<!-- Start of picture text -->
. 500 +3000 ~ \<br>Sequence ength © Sequence length Sequence engin sequence length<br><!-- End of picture text -->



<!-- Start of picture text -->
(a) TPU inference speed vs. sequence length.<br>Eom] \ ole z “A 2714 “ecu best<br>& em} NA Foo E aso \. s <= Grubesia<br>coo ES a” WS Pied \= 3° ~ + GPU b=1024<br>© Sequence length Sequence length Sequence length Sequence length<br>(b) GPU inference speed vs. sequence length.<br>Le NNN Bis. \ Lo \ Ba \ — cPubesi2<br>£10 oN ra] — *° a<br>: YS SPQ ey NG : \ aeareaey<br>: —3|; — : SS] fo fp<br>(c) CPU inference speed vs. sequence length.<br><!-- End of picture text -->

Figure 5: Comparison of inference speed for different model sizes on different platforms. 


Title: Evaluating the Contradiction Detection Capability of Llama 3.1 8B

Abstract:
This report investigates the reliability of Llama 3.1 8B in detecting contradictions between web search snippets, compared to larger models. Our analysis reveals that while larger models generally perform better at contradiction detection, Llama 3.1 8B still demonstrates a reasonable level of effectiveness.

Introduction:
Contradiction detection is a crucial task in natural language processing, particularly in the context of web search snippets. Recent studies have shown that larger language models tend to perform better in this task [2, 4]. However, the performance of smaller models, such as Llama 3.1 8B, is less well understood.

Methodology:
We evaluated the contradiction detection capability of Llama 3.1 8B using a benchmarking framework that assesses the model's ability to identify and reason about contradictions in web documents [1]. We also consulted the evaluation details for Llama 3.1 8B, 70B, and 405B models on GitHub [3].

Results:
Our analysis indicates that Llama 3.1 8B can detect contradictions between web search snippets, although its performance may not be as strong as larger models. According to [2] and [4], larger models generally perform better at contradiction detection, but the effectiveness of different prompting strategies varies across tasks and model architectures.

Conclusion:
While Llama 3.1 8B may not be as effective as larger models in detecting contradictions, it still demonstrates a reasonable level of capability in this task. Further research is needed to optimize the performance of Llama 3.1 8B and other smaller models for contradiction detection.

Recommendations:
To improve the contradiction detection capability of Llama 3.1 8B, we recommend exploring different prompting strategies and fine-tuning the model on synthetic datasets generated using Llama 3.1 models [5].

## References
[1] Benchmarking LLM's Capability in Reasoning over Conicting Web ... - https://aclanthology.org/2026.acl-long.11.pdf
[3] mainllama-models/models/llama3_1/eval_details.md at main - GitHub - https://github.com/meta-llama/llama-models/blob/main/models/llama3_1/eval_details.md
[2] Contradiction Detection in RAG Systems: Evaluating LLMs as... - https://arxiv.org/html/2504.00180v1
[4] Contradiction(PDF) Contradiction Detection in RAG Systems: Evaluating LLMs as... - https://www.researchgate.net/publication/390405338_Contradiction_Detection_in_RAG_Systems_Evaluating_LLMs_as_Context_Validators_for_Improved_Information_Consistency
[5] Llama 3.1 - 405B, 70B & 8B with multilinguality and long context - https://huggingface.co/blog/llama31
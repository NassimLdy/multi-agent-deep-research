# Research report: What are the main limits of small open LLMs (around 8B parameters) in agentic workflows?

## Summary
They can also miss subtle relationships, misinterpret vague instructions, and struggle with multi-step logic [1]. However, fine-tuning small and open LLMs can unlock their potential and reduce the risk of data breaches or non-compliance with regulations [2].

## Findings

### What are the primary limitations of small open LLMs (around 8B parameters) in terms of their ability to understand and respond to complex user requests?
- Small LLMs can get stuck in infinite tool-calling loops because they cannot reason about what 'done' actually means. [3]
- Small LLMs can miss subtle relationships, misinterpret vague instructions, and struggle with multi-step logic. [1]
- The brittleness in handling complex, multi-step reasoning tasks limits the practical use of smaller LLMs. [4]

### How do the limitations of small open LLMs impact the efficiency and effectiveness of agentic workflows, such as task automation and decision-making?
- Small models get stuck in infinite tool-calling loops because they cannot reason about what “done” actually means. [3]
- Small LLMs can be fast, cheap, and easy to deploy, but their lower parameter count often sacrifices reasoning depth and contextual recall. [1]
- For agents, the minimum viable intelligence in our experience is 30B–70B on-premises, or a capable cloud foundation model for anything requiring judgment. [3]

### Can small open LLMs be fine-tuned or adapted to overcome their limitations in agentic workflows, and if so, what are the potential benefits and challenges?
- Small open LLMs can be fine-tuned or adapted to overcome their limitations in agentic workflows. [5]
- Fine-tuning small and open LLMs can unlock their potential and reduce the risk of data breaches or non-compliance with regulations. [2]
- Fine-tuning small LLMs can match or exceed the performance of larger zero-shot models at a fraction of the cost. [6]

## References
[1] The Core Limitations of Small Language Models and How to Overcome... - https://hoop.dev/blog/the-core-limitations-of-small-language-models-and-how-to-overcome-them
[2] Unveiling the Secret Recipe:A Guide For Supervised Fine-Tuning... - https://arxiv.org/html/2412.13337v1
[3] 6/02/23The 8B Parameter Reality Check: When to Use Small Models and When... - https://moto-westai.github.io/blog/2026/02/23/8b-parameter-reality-check/
[4] Complex Reasoning in LLMs: Why do Smaller Models Struggle? - https://www.analyticsvidhya.com/blog/2024/10/complex-reasoning-in-llms/
[5] Fine-tuning small and open LLMs to automate geoscience data... - https://www.sciencedirect.com/science/article/pii/S259019742500093X
[6] Distillation with Programmatic Data Curation: Smarter LLMs, 5-30x... - https://www.tensorzero.com/blog/distillation-programmatic-data-curation-smarter-llms-5-30x-cheaper-inference/
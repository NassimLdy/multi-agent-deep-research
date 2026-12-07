# Research report: What are the main limits of small open LLMs (around 8B parameters) in agentic workflows?

## Summary
Small open LLMs have limitations in complex reasoning, particularly in multi-step tasks [1]. These limitations cannot be fully overcome by prompt engineering or model size increases [2]. However, fine-tuning or adapting small open LLMs can help overcome their limitations in agentic workflows [3].

## Findings

### What are the primary limitations of small open LLMs (around 8B parameters) in terms of their ability to understand and respond to complex user requests?
- No verified source answers this sub-question.

### How do the limitations of small open LLMs impact the efficiency and effectiveness of agentic workflows, such as task automation and decision-making?
- Small open LLMs have limitations in complex reasoning, particularly in multi-step tasks. [1]
- The context window of small open LLMs degrades well before their claimed limit of 8k-32k. [4]
- The limitations of small open LLMs require architectural additions to work around, and cannot be fully overcome by prompt engineering or model size increases. [2]

### Can small open LLMs be fine-tuned or adapted to overcome their limitations in agentic workflows, and if so, what are the potential benefits and challenges?
- Small open LLMs can be fine-tuned or adapted to overcome their limitations in agentic workflows. [3]
- Fine-tuning small language models can enable faster, cheaper, and more private agentic AI workflows. [3]
- Small language models can be turned into purpose-built AI agents through fine-tuning. [5]

## Limitations

- No verified source answered: What are the primary limitations of small open LLMs (around 8B parameters) in terms of their ability to understand and respond to complex user requests?

## References
[1] Complex Reasoning in LLMs: Why do Smaller Models Struggle? - https://www.analyticsvidhya.com/blog/2024/10/complex-reasoning-in-llms/
[2] LLM Limitations & Workarounds 2026: 8 Key Constraints - https://www.promptquorum.com/prompt-engineering/ai-limitations-what-llms-cant-do
[3] AgentMerge: Enhancing Generalization in Fine-Tuned LLM Agents - https://arxiv.org/abs/2512.15943
[4] The 8B Parameter Reality Check: When to Use Small Models and When to ... - https://moto-westai.github.io/blog/2026/02/23/8b-parameter-reality-check/
[5] GitHub - RavaniRoshan/llm-finetuning-toolkit: The all-in-one... - https://github.com/RavaniRoshan/llm-finetuning-toolkit
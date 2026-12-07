Title: Limitations of Small Open LLMs in Agentic Workflows

Abstract:
This report explores the main limitations of small open Large Language Models (LLMs) with around 8 billion parameters in agentic workflows. Our analysis reveals that these models struggle with tasks that require accurate assessment of completion and recognition of failure states.

Introduction:
Agentic workflows involve AI agents that can perform tasks independently, making decisions based on their environment. However, small open LLMs with around 8 billion parameters face significant limitations in these workflows.

The 8B Wall:
The concept of the "8B wall" is introduced in [2], which suggests that most small models hit a wall around 8 billion parameters. This limitation is further explained in [4], which states that small models get stuck in infinite tool-calling loops because they cannot reason about what "done" actually means.

Reasoning and Completion:
Agentic loops require a model to accurately assess whether a task is complete and to recognize its own failure states [4]. Small models fail to meet this requirement, leading to infinite loops and poor performance.

Comparison with Large Models:
In contrast, large language models with more parameters (up to 20B) are often superior for agentic workloads, as they can provide schema- and API-constrained accuracy [5].

Conclusion:
The main limits of small open LLMs in agentic workflows are their inability to reason about completion and failure states, leading to infinite loops and poor performance. These limitations are a result of the 8B wall, where small models struggle to meet the demands of agentic tasks.

Recommendations:
For agentic workflows, it is recommended to use larger language models (up to 20B parameters) that can provide better performance and accuracy. However, for schema- and API-constrained accuracy, small language models (1-12B params) can be sufficient and even superior [5].

## References
[2] The 8B Wall: Why Small Models Keep Failing Your Agents - https://moto-westai.github.io/2026/03/25/the-8b-wall/
[4] 6/02/23The 8B Parameter Reality Check: When to Use Small Models and When... - https://moto-westai.github.io/blog/2026/02/23/8b-parameter-reality-check/
[5] Small Language Models for Agentic Systems: A Survey of... - https://arxiv.org/abs/2510.03847
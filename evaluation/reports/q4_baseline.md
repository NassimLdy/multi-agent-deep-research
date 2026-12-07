**Research Report: Limitations of Small Open LLMs in Agentic Workflows**

**Introduction**

The use of small open Large Language Models (LLMs) with around 8 billion parameters has gained popularity in agentic workflows, where AI agents are deployed locally on small, cheap models. However, these models have been found to have significant limitations. This report aims to identify the main limits of small open LLMs in agentic workflows based on recent research.

**Limitations of Small Open LLMs**

According to [1], small models with around 8 billion parameters are often referred to as hitting the "8B Wall." This wall is a result of the model's inability to accurately assess whether a task is complete and recognize its own failure states. This limitation is particularly evident in agentic loops, where the model is required to reason about what "done" actually means [2].

Furthermore, small LLMs are prone to getting stuck in infinite tool-calling loops due to their inability to maintain state, adhere to strict JSON schemas, respect hardware memory limits, and avoid circular execution patterns [4]. This degradation in performance is particularly rapid without explicit guardrails [4].

**Comparison with SLMs**

In contrast to LLMs, Small Language Models (SLMs) are optimized for efficiency and localized deployment, with parameter counts ranging from tens of millions to a few billion [5]. While SLMs may not have the same level of performance as LLMs, they are better suited for agentic workflows due to their ability to be deployed on small, cheap models.

**Conclusion**

In conclusion, the main limits of small open LLMs in agentic workflows are their inability to accurately assess task completion, recognize failure states, and maintain state. These limitations can lead to infinite tool-calling loops and rapid degradation in performance without explicit guardrails. As such, SLMs may be a more suitable choice for agentic workflows due to their efficiency and localized deployment capabilities.

**Recommendations**

Based on this research, we recommend that developers consider using SLMs in agentic workflows due to their ability to be deployed on small, cheap models. Additionally, explicit guardrails should be implemented to prevent the degradation in performance associated with small LLMs.

## References
[1] The 8B Wall: Why Small Models Keep Failing Your Agents - https://moto-westai.github.io/2026/03/25/the-8b-wall/
[2] 6/02/23The 8B Parameter Reality Check: When to Use Small Models and When... - https://moto-westai.github.io/blog/2026/02/23/8b-parameter-reality-check/
[4] LLM Agent Guardrails: The Engineering Playbook for Taking an 8B... - https://www.codcompass.com/en/kb/llm-agent-guardrails-the-engineering-playbook-for-taking-an-8b-local-model-from-53-to-99-on-agentic-workflows-429749
[5] Why SLMs Will Replace LLMs in Agent Architectures · Dasroot - https://dasroot.net/posts/2026/03/slms-replace-llms-agent-architectures/
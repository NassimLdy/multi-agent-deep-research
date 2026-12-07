# Research report: What are the main differences between static and dynamic orchestration in multi-agent LLM systems?

## Summary
Static orchestration in multi-agent LLM systems relies on static organizational structures [1] and introduces communication overhead, KV cache management challenges, and increased token consumption [2]. In contrast, dynamic orchestration approaches can dynamically select among different topologies based on task dependency graphs and domain characteristics [3].

## Findings

### What are the key characteristics of static orchestration in multi-agent LLM systems?
- Static orchestration in multi-agent LLM systems relies on static organizational structures. [1]

### How do dynamic orchestration approaches differ from static orchestration in terms of scalability and adaptability?
- Static orchestration approaches struggle to adapt as task complexity and agent numbers grow. [1]
- Dynamic orchestration approaches can dynamically select among different topologies based on task dependency graphs and domain characteristics. [3]

### What are the benefits and drawbacks of using static orchestration versus dynamic orchestration in multi-agent LLM systems?
- Static orchestration struggles to adapt as task complexity and agent numbers grow. [1]
- Dynamic orchestration can select among different topologies based on task dependency graphs and domain characteristics. [3]
- Static orchestration introduces communication overhead, KV cache management challenges, and increased token consumption. [2]

## References
[1] [2505.19591] Multi-Agent Collaboration via Evolving Orchestration - https://arxiv.org/abs/2505.19591
[2] The Systems Architecture of LLM Multi-Agent Systems: Routing, Memory ... - https://publishingindia.com/archive/ijkbcs/the-systems-architecture-of-llm-multi-agent-systems-routing-memory-and-resource-optimisation
[3] AdaptOrch: Task-Adaptive Multi-Agent Orchestration in the Era of LLM ... - https://arxiv.org/html/2602.16873v1
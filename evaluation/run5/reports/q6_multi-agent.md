# Research report: What are the main approaches to defending LLM agents against prompt injection?

## Summary
The main approaches to defending LLM agents against prompt injection include input sanitization, which can significantly reduce the impact of attacks [1], and adversarial training, which can be used to enhance the robustness of LLM agents [2]. Adversarial training can be combined with other techniques such as data augmentation [2]. Input sanitization can lower the attack success rate to near zero [1].

## Findings

### What are the most common types of prompt injection attacks on LLM agents?
- Prompt injection is the #1 security vulnerability in LLM applications. [3]
- Prompt injection exploits the common design of most LLMs where natural language instructions and data are processed together without clear separation. [4]
- Prompt injection attacks can be classified into adversarial prompt attacks, optimized attacks, model theft, and attacks on LLM applications. [5]

### How do different defense mechanisms, such as input filtering and sanitization, impact the performance of LLM agents?
- Input sanitization can significantly reduce the impact of attacks. [1]
- Input sanitization can lower the attack success rate to near zero. [1]

### Can adversarial training or other machine learning techniques be used to improve the robustness of LLM agents against prompt injection?
- Adversarial training can be used to enhance the robustness of LLM agents. [2]
- AdversariaLLM is a toolbox for LLM robustness research that includes adversarial training. [6]
- Adversarial training can be used to enhance the robustness of LLM agents, and can be combined with other techniques such as data augmentation. [2]

## References
[1] Securing LLM agents: From prompt sanitization to autonomous red... - https://www.sciencedirect.com/science/article/pii/S2667345226000015
[2] Advancing adversarial and LLM robustness in trustworthy AI: a ... - https://link.springer.com/article/10.1007/s10462-026-11558-x
[3] Prompt Injection Attacks: Types, Examples & Defenses - https://aisecurityandsafety.org/en/guides/prompt-injection/
[4] LLM_PromptLLM Prompt Injection Prevention - OWASP Cheat Sheet Series - https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
[5] Attack and defense techniques in large language models: A survey... - https://www.sciencedirect.com/science/article/pii/S0893608025012699
[6] AdversariaLLM: A Unified and Modular Toolbox for LLM Robustness Research - https://arxiv.org/html/2511.04316v1
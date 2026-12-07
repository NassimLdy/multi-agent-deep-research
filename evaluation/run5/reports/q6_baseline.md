Title: Defending LLM Agents Against Prompt Injection: A Review of Main Approaches

Abstract:
Prompt injection attacks pose a significant threat to Large Language Model (LLM) agents, compromising their security and integrity. This report reviews the main approaches to defending against such attacks, highlighting the effectiveness of different methods.

Introduction:
Prompt injection attacks can be categorized into direct and indirect attacks, with the latter achieving high success rates against unprotected systems [2]. To counter these threats, researchers have proposed various defense mechanisms.

Main Approaches:

1. **Training-based Defences**: These approaches attempt to internalize safety constraints within the model during optimization, making it more robust against attacks [3].
2. **Inference-time Approaches**: These methods operate on the model's output, detecting and mitigating attacks in real-time [3].
3. **Machine Learning-based Approaches**: These methods use machine learning techniques to detect and classify attacks, demonstrating high effectiveness in detecting prompt injection attacks [4].
4. **JailGuard**: A universal detection framework that operates on the principle that attacks are inherently less robust than benign ones, regardless of method or modality [1].

Conclusion:
The main approaches to defending LLM agents against prompt injection attacks include training-based defences, inference-time approaches, machine learning-based approaches, and JailGuard. These methods demonstrate varying levels of effectiveness in detecting and mitigating attacks, highlighting the need for a comprehensive defense strategy.

References:

[1] GitHub - tldrsec/prompt-injection-defenses
[2] Prompt Injection Attacks on Large Language Models: A ... -...
[3] Analysis of LLMs Against Prompt Injection and Jailbreak Attacks
[4] Comparative evaluation of machine learning methods for ... -...

## References
[2] Prompt Injection Attacks on Large Language Models: A ... -... - https://www.sciencedirect.com/org/science/article/pii/S1546221826001384
[3] Analysis of LLMs Against Prompt Injection and Jailbreak Attacks - https://dl.acm.org/doi/full/10.1145/3803628.3807972
[4] Comparative evaluation of machine learning methods for ... -... - https://link.springer.com/article/10.1007/s10207-026-01264-8
[1] GitHub - tldrsec/prompt-injection-defenses: Every practical and... - https://github.com/tldrsec/prompt-injection-defenses
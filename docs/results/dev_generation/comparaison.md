# Génération : questions DEV et calibration

Métriques globales ; le détail par langue (fr, en, ar) est dans chaque metrics.json. Refus P / R : précision et rappel sur les questions sans réponse.

| Configuration | n | langue OK | citations OK | refus OK | refus P / R | JSON valide | phrases avec marqueur (heuristique) | p50 (ms) | p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|
| gen_fake__fake | 24 | 0.583 | 0.611 | 0.75 | None / 0.0 | None | 0.478 | 0.0 | 0.0 |
| gen_hf__Qwen_Qwen2.5-7B-Instruct__4bit | 54 | 0.759 | 0.75 | 0.87 | 0.938 / 0.714 | 1.0 | 0.026 | 6786.0 | 9454.5 |
| gen_hf__Qwen_Qwen2.5-7B-Instruct__4bit__prompt_v2 | 54 | 1.0 | 0.645 | 0.833 | 0.875 / 0.667 | 0.944 | 0.25 | 6849.0 | 11467.4 |
| gen_hf__Qwen_Qwen2.5-7B-Instruct__4bit__qlora | 54 | 1.0 | 0.733 | 0.944 | 0.875 / 1.0 | 1.0 | 0.983 | 9636.2 | 12420.7 |
| gen_hf__microsoft_Phi-3.5-mini-instruct__4bit | 54 | 0.796 | 0.939 | 0.611 | None / 0.0 | 0.315 | 0.039 | 7494.9 | 14939.7 |
| gen_hf__microsoft_Phi-3.5-mini-instruct__8bit | 54 | 0.704 | 0.879 | 0.667 | 1.0 / 0.143 | 0.648 | 0.0 | 9922.2 | 23683.8 |
| gen_hf__microsoft_Phi-3.5-mini-instruct__fp16 | 54 | 0.759 | 1.0 | 0.611 | None / 0.0 | 0.444 | 0.074 | 5036.1 | 13546.9 |

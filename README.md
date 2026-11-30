# TP1 — Analyse comparative de pipelines de déploiement IA

EIGSI — Déploiement IA (EIA_IAB_09_019). Comparaison de quatre chaînes de déploiement d'un même modèle
**ResNet-18** sur **CPU** et **GPU** (Google Colab), suivant le découpage du cours :

**Haut niveau → Format du modèle → Middle level → Bas niveau → Matériel**

| # | Pipeline | Format | Middle level | Bas niveau | Matériel |
|---|---|---|---|---|---|
| CPU 1 | PyTorch → ONNX → OpenVINO | ONNX | OpenVINO Runtime | oneDNN | CPU Colab |
| CPU 2 | PyTorch → torch.compile | graphe FX (TorchDynamo) | TorchInductor | kernels C++/OpenMP + oneDNN | CPU Colab |
| GPU 1 | PyTorch → ONNX → TensorRT | ONNX | TensorRT (FP32, variante FP16) | CUDA / cuDNN / cuBLAS | GPU Colab (T4) |
| GPU 2 | PyTorch → torch.compile | graphe FX (TorchDynamo) | TorchInductor + CUDA Graphs | CUDA / cuDNN / Triton | GPU Colab (T4) |

PyTorch *eager* (non compilé) est aussi mesuré sur CPU et GPU comme ligne de base.

## Modèle et données

* **Modèle** : ResNet-18 pré-entraîné sur ImageNet, dernière couche remplacée par 10 sorties et fine-tunée
  3 époques sur CIFAR-10 (`00_prepare_cifar10.ipynb`). Le même checkpoint est utilisé par les quatre pipelines.
* **Données** : les 50 premières images du jeu de test CIFAR-10 (32×32, 10 classes).
* **Prétraitement** (identique partout) : `Resize((224, 224))` → `ToTensor()` →
  `Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225))`. Les 50 tenseurs prétraités sont
  sauvegardés une fois (`benchmark_images.pt`), donc tous les pipelines reçoivent exactement les mêmes entrées.

## Organisation du dépôt

```
00_prepare_cifar10.ipynb        Préparation commune : indices, images prétraitées, fine-tuning, logits de référence
01_CPU_OpenVINO.ipynb           Pipeline CPU 1
02_CPU_TorchCompile.ipynb       Pipeline CPU 2 (+ ligne de base PyTorch eager CPU)
03_GPU_TensorRT.ipynb           Pipeline GPU 1 (TensorRT FP32 + variante FP16)
04_GPU_TorchCompile.ipynb       Pipeline GPU 2 (+ ligne de base PyTorch eager GPU)
05_comparaison_resultats.ipynb  Statistiques et graphiques comparatifs
results/                        Mesures brutes par répétition, statistiques, logits, environnement
figures/                        Graphiques utilisés dans le rapport
rapport_technique.md / .pdf     Rapport technique
```

## Protocole de mesure

Identique dans les quatre notebooks (le code de mesure est le même) :

* batch size 1, poids FP32, 10 inférences de chauffe exclues des mesures ;
* temps de compilation / conversion mesuré séparément et exclu du benchmark ;
* **5 répétitions** d'une passe sur les 50 images → moyenne, écart-type, min, max et coefficient de variation ;
* chaque inférence part d'un tableau en mémoire hôte et y revient : les transferts CPU↔GPU sont inclus ;
* **qualité** : précision Top-1, accord des prédictions avec PyTorch eager FP32, écart maximal des logits ;
* **énergie** : NVML sur GPU (compteur d'énergie de la carte), RAPL sur CPU s'il est accessible ; fenêtre de
  mesure d'au moins 5 s et puissance au repos mesurée pour isoler l'énergie dynamique. Sans capteur, la
  valeur est déclarée non disponible (aucune estimation n'est présentée comme une mesure).

## Exécution (Google Colab)

1. Ouvrir `00_prepare_cifar10.ipynb` avec un runtime **GPU** et l'exécuter entièrement. Les fichiers
   partagés sont écrits dans `MyDrive/AI_Deployment_TP/shared/`.
2. Exécuter `01` et `02` avec un runtime **CPU**, puis `03` et `04` avec un runtime **GPU**
   (*Exécution → Modifier le type d'exécution*). Chaque notebook écrit ses mesures dans
   `MyDrive/AI_Deployment_TP/results/`.
3. Exécuter `05_comparaison_resultats.ipynb` : il produit `results/results_summary.csv` et les figures.
4. Copier `results/` et `figures/` du Drive dans ce dépôt.

En local (hors Colab), les notebooks utilisent `./AI_Deployment_TP/` à la place de Google Drive.

## Résultats

Google Colab, Tesla T4 / Intel Xeon 2 vCPU, batch size 1, moyenne ± écart-type sur 5 répétitions de 50 images
(détail : [`results/results_summary.csv`](results/results_summary.csv)).

| Pipeline | Débit (images/s) | Latence (ms/image) | Top-1 | Accord avec PyTorch | Énergie GPU (mJ/image) |
|---|---:|---:|---:|---:|---:|
| CPU — ONNX + OpenVINO | 15,0 ± 2,5 | 68,5 ± 14,8 | 98 % | 100 % | n.d. |
| CPU — torch.compile | 8,3 ± 2,0 | 126,1 ± 32,1 | 98 % | 100 % | n.d. |
| GPU — ONNX + TensorRT FP32 | **642,6 ± 14,7** | **1,56 ± 0,04** | 98 % | 100 % | **107,0 ± 1,8** |
| GPU — torch.compile | 344,5 ± 4,7 | 2,90 ± 0,04 | 98 % | 100 % | 202,8 ± 3,7 |
| *GPU — TensorRT FP16 (variante)* | *1 057,3 ± 204,9* | *0,98 ± 0,24* | *98 %* | *100 %* | *55,5 ± 3,8* |

![Débit](figures/throughput.png)
![Latence](figures/latency.png)

## Principales conclusions

* **GPU** : TensorRT est 1,9× plus rapide que torch.compile et consomme 1,9× moins d'énergie par image.
  En FP16, il gagne encore 1,65× sans changer aucune prédiction.
* **CPU** : OpenVINO est 1,8× plus rapide que torch.compile, qui ne fait pas mieux que PyTorch non compilé dans cette
  configuration.
* **GPU contre CPU** : environ 43× plus d'images par seconde avec le meilleur pipeline GPU.
* **Qualité** : les sept configurations donnent exactement les mêmes 50 prédictions (Top-1 98 %), avec des écarts de
  logits inférieurs à 2·10⁻⁵ en FP32.
* **Stabilité** : les mesures GPU compilées sont stables (CV de 1 à 2 %). Les mesures CPU sont bruitées
  (CV de 17 à 27 %), car les vCPU de la VM Colab sont partagés.

L'analyse complète est dans le [rapport technique](rapport_technique.pdf) ([version Markdown](rapport_technique.md)).

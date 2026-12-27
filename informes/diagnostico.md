# Diagnóstico 2026-12-27 22:28 UTC
## Modelos Gemini (generateContent)
```
gemini-2.5-flash-preview-tts
gemini-2.5-pro-preview-tts
gemma-4-26b-a4b-it
gemma-4-31b-it
gemini-flash-latest
gemini-flash-lite-latest
gemini-pro-latest
gemini-2.5-pro
gemini-2.5-flash
gemini-2.5-flash-lite
gemini-2.5-flash-image
gemini-3-flash-preview
gemini-3.1-pro-preview
gemini-3.1-pro-preview-customtools
gemini-3.1-flash-lite-preview
gemini-3.1-flash-lite
gemini-3-pro-image-preview
gemini-3-pro-image
nano-banana-pro-preview
gemini-3.1-flash-image-preview
gemini-3.1-flash-image
gemini-3.1-flash-lite-image
gemini-nano-banana-2.1
gemini-nano-banana-3
gemini-3.5-flash
gemini-3.5-flash-lite
gemini-omni-flash-preview
gemini-omni-1.1-flash
gemini-omni-1.2-flash
gemini-3.5-transcribe
gemini-3.6-flash
gemini-3.7-flash
gemini-3.8-flash
gemini-4-argon
gemini-4-carbon
gemini-4-hydrogen
gemini-4-neon
gemini-helium
gemini-4-helium
lyria-3-clip-preview
lyria-3-pro-preview
lyria-3.5
lyria-4
gemini-3.1-flash-tts-preview
gemini-3.8-flash-tts
gemini-3.8-flash-lite-tts
gemini-robotics-er-2-preview
gemini-2.5-computer-use-preview-10-2025
gemini-transcribe-1
antigravity-preview-05-2026
antigravity-preview-09-2026
antigravity-preview-latest
deep-research-max-preview-04-2026
deep-research-preview-04-2026
```
## Sonda modelos Gemini (plan gratuito)
```
texto gemini-3.1-pro-preview: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
texto gemini-2.5-pro: 404 {
  "error": {
    "code": 404,
    "message": "This model models/gemini-2.5-pro is no longer available to new users. Please update your code to use models/gemini-3.8-flash for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-st
texto gemini-3.5-flash: 200 
texto gemini-3-flash-preview: 200 
texto gemini-2.5-flash: 404 {
  "error": {
    "code": 404,
    "message": "This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs
imagen gemini-3.1-flash-image: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
imagen gemini-2.5-flash-image: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
imagen gemini-3-pro-image: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
voz gemini-3.1-flash-tts-preview: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
voz gemini-2.5-flash-preview-tts: 200 audio/L16;codec=pcm;rate=24000
voz gemini-2.5-pro-preview-tts: 429 {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* 
```
## Cuota Kaggle
```
resource  used   remaining  total   refreshAt                  
--------  -----  ---------  ------  -------------------------  
GPU       5.03h  24.97h     30.00h  2027-01-02T00:00:00+00:00  
TPU       0.00h  20.00h     20.00h  2027-01-02T00:00:00+00:00  
```
## Sonda GPU Kaggle
```
Kernel version 4 successfully pushed.  Please check progress at https://www.kaggle.com/code/<usuario>/mh-sonda

[  1.0 min] <usuario>/mh-sonda has status "KernelWorkerStatus.QUEUED"
[ 24.2 min] <usuario>/mh-sonda has status "KernelWorkerStatus.COMPLETE"
Downloading sonda.json to /tmp/sonda

Output file downloaded to /tmp/sonda/sonda.json
Kernel log downloaded to /tmp/sonda/mh-sonda.log 

  0%|          | 0.00/800 [00:00<?, ?B/s]
100%|██████████| 800/800 [00:00<00:00, 6.32MB/s]

{
 "kernel": "mh-sonda",
 "inicio": 1798410560.4677339,
 "estado_kaggle": "<usuario>/mh-sonda has status \"KernelWorkerStatus.COMPLETE\"",
 "minutos": 24.2,
 "resultado": "ok"
}
{
 "inicio": 1798411971.6005642,
 "nvidia_smi": "name, memory.total [MiB]\nTesla T4, 15360 MiB\nTesla T4, 15360 MiB\n",
 "python": "3.13.16 (main, Oct  1 2026, 15:40:24) [GCC 13.3.0]",
 "torch": "2.11.0+cu130 True 2\n",
 "pip_libs": "accelerate                            1.15.0\ndiffusers                             0.42.0\ntorch                                 2.11.0+cu130\ntransformers                          5.20.2\n",
 "internet_hf": "HTTP/2 200 \n",
 "internet_pypi": "OK\n",
 "disco": "/dev/loop2       20G  104K   20G   1% /kaggle/working\noverlay         8.0T  5.6T  2.5T  70% /\n",
 "ram": "               total        used        free      shared  buff/cache   available\nMem:              31           1          25           0           4          30\n",
 "fin": 1798411988.5390549
}```

from datasets import load_dataset
import json

from huggingface_hub import HfApi, login, create_repo
import glob
import os

print("正在登录 HuggingFace...")
try:
    login(token=os.environ.get("HF_TOKEN"))
    print("✓ 使用环境变量登录成功")
except Exception as e:

    print(f"❌ 登录失败: {e}")
    exit(1)

# 加载数据集
dataset = load_dataset("wangzh12023/HuChenFeng-live-dialogue", split="train")
for i in range(min(5, len(dataset))):
    print(f"\n【样本 {i+1}】")
    print("-" * 80)
    
    example = dataset[i]
    print(example)

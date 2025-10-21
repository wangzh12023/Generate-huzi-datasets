from datasets import load_dataset
from huggingface_hub import HfApi, login, create_repo
import glob
import os
from configs_ import *



print("正在登录 HuggingFace...")
try:
    login(token=os.environ.get("HF_TOKEN"))
    print("✓ 使用环境变量登录成功")
except Exception as e:
    print(f"❌ 登录失败: {e}")
    exit(1)


root = "./dialogues"
files = sorted(glob.glob(os.path.join(root, "**/*.jsonl"), recursive=True))

dataset = load_dataset("json", data_files=files, split="train")


os.makedirs(DATA_DIR, exist_ok=True)

# 格式1: Parquet（HF推荐格式）
data_dir = os.path.join(DATA_DIR, "data")
os.makedirs(data_dir, exist_ok=True)
parquet_path = os.path.join(data_dir, "train-00000-of-00001.parquet")
dataset.to_parquet(parquet_path)
print(f"✓ Parquet格式已保存: {parquet_path}")

# 格式2: JSONL（备用格式）
jsonl_path = os.path.join(DATA_DIR, "train.jsonl")
dataset.to_json(jsonl_path, orient="records", lines=True)
print(f"✓ JSONL格式已保存: {jsonl_path}")



print(f"\n正在推送数据集到 HuggingFace Hub: {HF_USERNAME}/{DATASET_NAME}")
repo_id = f"{HF_USERNAME}/{DATASET_NAME}"

try:
    # 创建仓库（如果不存在）
    create_repo(repo_id=repo_id, repo_type="dataset", exist_ok=True, private=False)
    print(f"✓ 数据集仓库已创建/确认存在")
    
    # 推送数据集（会自动推送Parquet格式）
    dataset.push_to_hub(
        repo_id=repo_id,
        private=False,
        commit_message="feat:  Upload version 1.2.0 dataset, reconstruct data"
    )
    print(f"✓ Parquet数据已成功上传!")
    
    # 额外推送JSONL文件到仓库
    print("\n正在上传JSONL文件...")
    api = HfApi()
    api.upload_file(
        path_or_fileobj=jsonl_path,
        path_in_repo="train.jsonl",
        repo_id=repo_id,
        repo_type="dataset",
        commit_message="feat: Add v1.2.0 JSONL format"
    )
    print(f"✓ JSONL文件已成功上传!")
    
    # # 可选：上传README
    # readme_path = os.path.join(DATA_DIR, "README.md")
    # if os.path.exists(readme_path):
    #     api.upload_file(
    #         path_or_fileobj=readme_path,
    #         path_in_repo="README.md",
    #         repo_id=repo_id,
    #         repo_type="dataset",
    #         commit_message="Add README"
    #     )
    #     print(f"✓ README已上传")
    
   
except Exception as e:
    print(f"❌ 上传失败: {e}")
    print("数据已保存到本地，你可以稍后手动上传")


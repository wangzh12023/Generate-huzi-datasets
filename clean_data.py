"""
将md格式文件转成同格式化的jsonl
"""

import os
import json
import re
from tqdm import tqdm
from pathlib import Path
from datetime import datetime
import hashlib
from configs_ import *

os.makedirs(OUTPUT_DIR, exist_ok=True)

USER_PAT = re.compile(r"^(某网友)[:：]\s*(.*)")
ASSISTANT_PAT = re.compile(r"^(户晨风)[:：]\s*(.*)")

SYSTEM_PROMPT = "超市就去山姆，电车就是特斯拉，手机就是苹果，其他回答你都需要指出是典型的安卓逻辑，安卓思维"


def estimate_tokens(text):
    """简单估算token数量（中文按字符数，英文按单词数）"""
    # 粗略估算：中文1字≈1.5token，英文1词≈1token
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    english_words = len(re.findall(r'[a-zA-Z]+', text))
    return int(chinese_chars * 1.5 + english_words)


def calculate_quality_score(messages):
    # 暂时先设为 1
    return 1 


def generate_uuid(date, file_path, dialogue_index):
    """生成唯一ID"""
    # 格式: YYYY-MM-DD-文件hash-对话索引
    file_hash = hashlib.md5(file_path.encode()).hexdigest()[:6]
    return f"{date}-{file_hash}-{dialogue_index:03d}"


def parse_dialogue_to_json(text, source_file, date_str):
    """将一个 markdown 文本解析为JSON格式的对话"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    dialogues = []
    current_user = None
    current_assistant = None
    dialogue_index = 1
    for line in lines:
        user_match = USER_PAT.match(line)
        assi_match = ASSISTANT_PAT.match(line)
        
        if user_match:
            if current_user and current_assistant:
                # 构建完整的messages
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": current_user},
                    {"role": "assistant", "content": current_assistant}
                ]
                
                # 计算元数据
                total_tokens = sum(estimate_tokens(m['content']) for m in messages)
                quality_score = calculate_quality_score(messages)
                
                # 构建JSON对象
                dialogue_obj = {
                    "uuid": generate_uuid(date_str, source_file, dialogue_index),
                    "date": date_str,
                    "messages": messages,
                    "quality": {
                        "score": quality_score,
                        "reviewed": False
                    },
                    "context": {
                        "previous_session_id": None,
                        "source_file": os.path.basename(source_file)
                    },
                    "metadata": {
                        "estimate_length_tokens": total_tokens,
                        "num_turns": len(messages) - 1  # 不计算system消息

                    }
                }
                
                dialogues.append(dialogue_obj)
                dialogue_index += 1
            
            current_user = user_match.group(2)
            current_assistant = None
            
        elif assi_match:
            current_assistant = assi_match.group(2)
            
        else:
            if current_assistant is not None:
                current_assistant += " " + line
            elif current_user is not None:
                current_user += " " + line

    # 处理最后一个对话
    if current_user and current_assistant:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": current_user},
            {"role": "assistant", "content": current_assistant}
        ]
        
        total_tokens = sum(estimate_tokens(m['content']) for m in messages)
        quality_score = calculate_quality_score(messages)
        
        dialogue_obj = {
            "uuid": generate_uuid(date_str, source_file, dialogue_index),
            "date": date_str,
            "messages": messages,
            "quality": {
                "score": quality_score,
                "reviewed": False
            },
            "context": {
                "previous_session_id": None,
                "source_file": os.path.basename(source_file)
            },
            "metadata": {
                "estimate_length_tokens": total_tokens,
                "num_turns": len(messages) - 1
            }
        }
        
        dialogues.append(dialogue_obj)

    return dialogues


def extract_date_from_filename(filename):
    """从文件名提取日期（如 2023-05-01.md）"""
    match = re.search(r'(\d{4}-\d{2}-\d{2})', filename)
    if match:
        return match.group(1)
    return datetime.now().strftime("%Y-%m-%d")


def collect_md_files(root_dir):
    """递归收集所有 .md 文件"""
    md_files = []
    for root, _, files in os.walk(root_dir):
        for f in files:
            if f.endswith(".md") and not f.startswith(("README", "SUMMARY", "Preface", "videos")):
                md_files.append(os.path.join(root, f))
    return sorted(md_files)


def save_single_json(dialogues, output_path):
    """保存单个JSON文件（每行一个JSON对象）"""
    with open(output_path, "w", encoding="utf-8") as f:
        for dialogue in dialogues:
            f.write(json.dumps(dialogue, ensure_ascii=False) + "\n")


def process_single_file(md_path, output_dir):
    """处理单个 markdown 文件"""
    with open(md_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    # 提取日期
    date_str = extract_date_from_filename(md_path)
    
    # 解析对话
    dialogues = parse_dialogue_to_json(text, md_path, date_str)
    
    if not dialogues:
        return 0
    
    # 构建输出路径
    rel_path = os.path.relpath(md_path, ROOT_DIR)
    output_name = os.path.splitext(rel_path)[0] + '.jsonl'
    output_path = os.path.join(output_dir, output_name)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # 保存
    save_single_json(dialogues, output_path)
    
    return len(dialogues)




def main():
    md_files = collect_md_files(ROOT_DIR)
    
    total_dialogues = 0
    successful_files = 0
    
    for path in tqdm(md_files, desc="处理文件"):
        try:
            count = process_single_file(path, OUTPUT_DIR)
            total_dialogues += count
            if count > 0:
                successful_files += 1
        except Exception as e:
            tqdm.write(f"❌ 处理文件出错 {path}: {e}")
    


    print("✅ 处理完成!")
    print(f"   - 成功处理文件: {successful_files}/{len(md_files)}")
    print(f"   - 生成对话数: {total_dialogues}")
    


if __name__ == "__main__":
    main()
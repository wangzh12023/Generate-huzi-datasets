import os
import re
from zai import ZhipuAiClient
from typing import List

# 初始化客户端
client = ZhipuAiClient(api_key="xxx")

SYSTEM_PROMPT = """你是一个极其专业的对话内容编辑，擅长将原本大段的文本对话内容，或者某个人的长段发言转化成成对的围绕某个主题的片段对话，改善后的片段对话内容每一段不应该太长但是应该保留原有说话人的语言细节，说话风格和核心思想观点，对于一些没有意义的对话你应该大胆的合理的剔除掉，只保留高质量对话

我发给你的内容是网红主播户晨风的直播内容转成的文字稿，他直播的主要内容，要么是自己一个人讲话，要么是和网友连麦。
你的任务是通过给你的内容提炼出某网友: xxx 户晨风:xxx的这种对话形式以便于我把这些清洗后的数据作为微调模型的高质量数据

输出要求：
1. 只输出对话内容，不要添加任何标题、说明或其他额外文字
2. 保持"某网友："和"户晨风："的格式不变
3. 对话之间用空行分隔
4. 不要添加序号、块号等标记
5. 某网友的语言可以改变，但是户晨风的对话风格要保持不变，你需要将某网友的内容变成提问的形式，以便于将来微调模型时能更好地模拟对话
6. 你最终的输出内容必须保证是某网友和户晨风成对出现，不能出现某网友单独发言或者户晨风单独发言的情况，或者者出现连续多句户晨风发言的情况
"""


def collect_md_files(root_dir: str) -> List[str]:
    """递归收集所有 .md 文件"""
    md_files = []
    for root, _, files in os.walk(root_dir):
        for f in files:
            if f.endswith(".md") and not f.startswith(("README", "SUMMARY", "Preface", "videos")):
                md_files.append(os.path.join(root, f))
    return sorted(md_files)


def split_into_dialogue_chunks(content: str, max_chars: int = 4000) -> List[str]:
    """
    将内容按对话对分块，确保每个块不超过最大字符数，且是完整的对话对
    
    Args:
        content: 原始文本内容
        max_chars: 每个块的最大字符数
    
    Returns:
        分块后的文本列表
    """
    # 使用正则表达式匹配对话模式
    # 匹配 "某网友：" 或 "户晨风：" 开头的段落
    dialogue_pattern = r'((?:某网友|户晨风)：[^\n]*(?:\n(?!(?:某网友|户晨风)：)[^\n]*)*)'
    
    dialogues = re.findall(dialogue_pattern, content, re.MULTILINE)
    
    if not dialogues:
        # 如果没有匹配到对话格式，按段落分割
        paragraphs = content.split('\n\n')
        return chunk_by_size(paragraphs, max_chars)
    
    chunks = []
    current_chunk = []
    current_size = 0
    dialogue_pair = []
    
    for dialogue in dialogues:
        dialogue = dialogue.strip()
        if not dialogue:
            continue
            
        dialogue_size = len(dialogue)
        
        # 判断是某网友还是户晨风
        if dialogue.startswith('某网友：'):
            # 如果之前有未完成的对话对，先保存
            if dialogue_pair:
                pair_text = '\n\n'.join(dialogue_pair)
                if current_size + len(pair_text) > max_chars and current_chunk:
                    chunks.append('\n\n'.join(current_chunk))
                    current_chunk = []
                    current_size = 0
                
                current_chunk.append(pair_text)
                current_size += len(pair_text)
                dialogue_pair = []
            
            # 开始新的对话对
            dialogue_pair = [dialogue]
        
        elif dialogue.startswith('户晨风：'):
            # 添加到当前对话对
            dialogue_pair.append(dialogue)
            
            # 对话对完整，检查是否需要添加到chunk
            pair_text = '\n\n'.join(dialogue_pair)
            
            if current_size + len(pair_text) > max_chars:
                if current_chunk:
                    chunks.append('\n\n'.join(current_chunk))
                    current_chunk = []
                    current_size = 0
                
                # 如果单个对话对就超过max_chars，单独成块
                if len(pair_text) > max_chars:
                    chunks.append(pair_text)
                    dialogue_pair = []
                    continue
            
            current_chunk.append(pair_text)
            current_size += len(pair_text)
            dialogue_pair = []
    
    # 处理剩余的内容
    if dialogue_pair:
        pair_text = '\n\n'.join(dialogue_pair)
        if current_size + len(pair_text) > max_chars and current_chunk:
            chunks.append('\n\n'.join(current_chunk))
            current_chunk = [pair_text]
        else:
            current_chunk.append(pair_text)
    
    if current_chunk:
        chunks.append('\n\n'.join(current_chunk))
    
    return chunks


def chunk_by_size(items: List[str], max_chars: int) -> List[str]:
    """按大小将项目分组成块"""
    chunks = []
    current_chunk = []
    current_size = 0
    
    for item in items:
        item_size = len(item)
        
        if current_size + item_size > max_chars:
            if current_chunk:
                chunks.append('\n\n'.join(current_chunk))
                current_chunk = []
                current_size = 0
            
            # 如果单个项目就超过max_chars，单独成块
            if item_size > max_chars:
                chunks.append(item)
                continue
        
        current_chunk.append(item)
        current_size += item_size
    
    if current_chunk:
        chunks.append('\n\n'.join(current_chunk))
    
    return chunks


def process_chunk_with_ai(chunk_text: str) -> str:
    """使用 AI 处理单个文本块"""
    try:
        response = client.chat.completions.create(
            model="glm-4-flash",
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": chunk_text
                }
            ],
            temperature=0.6
        )
        result = response.choices[0].message.content.strip()
        # 移除可能的markdown代码块标记
        result = re.sub(r'^```[a-z]*\n', '', result)
        result = re.sub(r'\n```$', '', result)
        return result
    except Exception as e:
        print(f"处理文本块时出错: {e}")
        return ""


def process_md_file(file_path: str, output_base_dir: str = "./llm_processed"):
    """处理单个 Markdown 文件，保持目录结构"""
    print(f"\n处理文件: {file_path}")
    
    # 读取文件内容
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"读取文件失败 {file_path}: {e}")
        return
    
    # 分块
    chunks = split_into_dialogue_chunks(content, max_chars=4000)
    print(f"文件被分成 {len(chunks)} 个块")
    
    # 计算相对路径并创建对应的输出目录
    rel_path = os.path.relpath(file_path, './')
    output_file = os.path.join(output_base_dir, rel_path)
    output_dir = os.path.dirname(output_file)
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 处理每个块并收集结果
    processed_results = []
    for i, chunk in enumerate(chunks, 1):
        print(f"  处理块 {i}/{len(chunks)}...")
        result = process_chunk_with_ai(chunk)
        if result:
            print(result)
            processed_results.append(result)
    
    # 保存处理结果（只保存纯对话内容）
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            # 用两个空行分隔不同块的内容
            f.write('\n\n'.join(processed_results))
        print(f"✓ 结果已保存到: {output_file}")
    except Exception as e:
        print(f"保存文件失败 {output_file}: {e}")


def main():
    """主函数"""
    root_dir = "./" #改成文件对应的根目录
    output_dir = "./llm_processed"
    
    print("开始收集 Markdown 文件...")
    md_files = collect_md_files(root_dir)
    print(f"找到 {len(md_files)} 个文件")
    
    # 处理每个文件
    for i, file_path in enumerate(md_files, 1):
        print(f"\n[{i}/{len(md_files)}]")
        process_md_file(file_path, output_dir)
    
    print(f"\n✓ 所有文件处理完成！结果保存在 {output_dir} 目录")


if __name__ == "__main__":
    main()
# Streamlit AI智能伴侣
基于Streamlit开发的个性化AI聊天工具，对接Deepseek大模型，支持自定义昵称、人设性格，多聊天会话保存、历史对话加载/删除。

## 功能特性
1. 自定义AI昵称、性格人设，AI按照设定语气回复
2. 全部对话本地JSON持久化存档，多会话管理
3. 会话新建、加载、删除、二次编辑
4. 流式打字机输出对话，界面美观
5. Deepseek V4 Pro模型，支持思考增强

## 环境依赖
```bash
pip install streamlit openai python-dotenv
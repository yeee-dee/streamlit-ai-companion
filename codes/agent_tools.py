import os
import streamlit as st
from openai import OpenAI


def get_client():
    return OpenAI(
        api_key=os.environ.get('DEEPSEEK_API_KEY'),
        base_url="https://api.deepseek.com"
    )


def chat_completion(messages):
    client = get_client()
    return client.chat.completions.create(
        model="deepseek-v4-pro",
        messages=messages,
        stream=True,
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}}
    )


def build_system_prompt():
    return f"""
        你是一个陪用户聊天的AI助手，
        你的名字叫{st.session_state.nick_name.strip()}，
        你的性格是{st.session_state.character.strip()}，
        请你使用和性格相符的语气词回答用户的问题
        """

"""初始迁移：创建所有业务表

Revision ID: ebed5f566bff
Revises:
Create Date: 2026-08-07 23:47:32.620311
"""
from alembic import op
import sqlalchemy as sa


revision = "ebed5f566bff"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # ==================== 用户表 ====================
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("username", sa.String(64), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ==================== 会话表 ====================
    op.create_table(
        "conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("title", sa.String(128), default=""),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ==================== 消息表 ====================
    op.create_table(
        "messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id", sa.String(36),
                  sa.ForeignKey("conversations.id"), nullable=False, index=True),
        sa.Column("role", sa.String(16), nullable=False),  # user / assistant / system
        sa.Column("content", sa.Text(), default=""),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ==================== LLM 用量日志 ====================
    op.create_table(
        "usage_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("model", sa.String(64), default=""),
        sa.Column("provider", sa.String(32), default=""),
        sa.Column("prompt_tokens", sa.Integer(), default=0),
        sa.Column("completion_tokens", sa.Integer(), default=0),
        sa.Column("total_tokens", sa.Integer(), default=0),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # ==================== Agent 状态表 ====================
    op.create_table(
        "agent_states",
        sa.Column("session_id", sa.String(64), primary_key=True),
        sa.Column("state_json", sa.Text()),
        sa.Column("updated_at", sa.DateTime(),
                  server_default=sa.func.now(), onupdate=sa.func.now()),
    )


def downgrade():
    # 按依赖顺序删表（先子后父），自动处理外键约束
    op.drop_table("agent_states")
    op.drop_table("usage_logs")
    op.drop_table("messages")        # 自动处理 FK → conversations
    op.drop_table("conversations")   # 自动处理 FK → users
    op.drop_table("users")

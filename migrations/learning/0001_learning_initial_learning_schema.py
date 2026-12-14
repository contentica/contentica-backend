"""Initial learning schema

Revision ID: 0001_learning
Revises:
Create Date: 2026-12-14 20:01:30.206375
"""
from alembic import op
import sqlalchemy as sa


revision = '0001_learning'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'favorites',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'material_id'),
    )
    op.create_table(
        'trajectories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trajectories_user_id', 'trajectories', ['user_id'], unique=False)
    op.create_table(
        'trajectory_items',
        sa.Column('trajectory_id', sa.Integer(), nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('position >= 1', name='ck_trajectory_item_position'),
        sa.ForeignKeyConstraint(['trajectory_id'], ['trajectories.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('trajectory_id', 'material_id'),
        sa.UniqueConstraint('trajectory_id', 'position', deferrable=True, initially='DEFERRED', name='uq_trajectory_item_position'),
    )


def downgrade():
    op.drop_table('trajectory_items')
    op.drop_index('ix_trajectories_user_id', table_name='trajectories')
    op.drop_table('trajectories')
    op.drop_table('favorites')

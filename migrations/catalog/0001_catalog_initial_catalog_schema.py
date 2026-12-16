"""Initial catalog schema

Revision ID: 0001_catalog
Revises:
Create Date: 2026-12-14 20:01:27.091497
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001_catalog'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'directions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('slug', sa.String(length=80), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_table(
        'materials',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('direction_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('format', sa.String(length=20), nullable=False),
        sa.Column('level', sa.String(length=20), nullable=False),
        sa.Column('tags', postgresql.ARRAY(sa.String(length=60)), nullable=False),
        sa.CheckConstraint("format IN ('article', 'video', 'course', 'book')", name='ck_material_format'),
        sa.CheckConstraint("level IN ('beginner', 'intermediate', 'advanced')", name='ck_material_level'),
        sa.ForeignKeyConstraint(['direction_id'], ['directions.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_materials_direction_id', 'materials', ['direction_id'], unique=False)
    op.create_table(
        'programs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('direction_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['direction_id'], ['directions.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_programs_direction_id', 'programs', ['direction_id'], unique=False)
    op.create_table(
        'program_items',
        sa.Column('program_id', sa.Integer(), nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.CheckConstraint('position >= 1', name='ck_program_item_position'),
        sa.ForeignKeyConstraint(['material_id'], ['materials.id']),
        sa.ForeignKeyConstraint(['program_id'], ['programs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('program_id', 'material_id'),
        sa.UniqueConstraint('program_id', 'position', name='uq_program_item_position'),
    )


def downgrade():
    op.drop_table('program_items')
    op.drop_index('ix_programs_direction_id', table_name='programs')
    op.drop_table('programs')
    op.drop_index('ix_materials_direction_id', table_name='materials')
    op.drop_table('materials')
    op.drop_table('directions')

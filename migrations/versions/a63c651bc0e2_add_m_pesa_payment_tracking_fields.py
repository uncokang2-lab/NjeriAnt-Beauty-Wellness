"""Add M-Pesa payment tracking fields

Revision ID: a63c651bc0e2
Revises: 24c0d397e391
"""

from alembic import op
import sqlalchemy as sa


revision = 'a63c651bc0e2'
down_revision = '24c0d397e391'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('payments', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('payer_phone', sa.String(length=20), nullable=True)
        )

        batch_op.add_column(
            sa.Column(
                'provider_checkout_request_id',
                sa.String(length=120),
                nullable=True
            )
        )

        batch_op.add_column(
            sa.Column(
                'provider_merchant_request_id',
                sa.String(length=120),
                nullable=True
            )
        )

        batch_op.add_column(
            sa.Column(
                'provider_receipt_number',
                sa.String(length=120),
                nullable=True
            )
        )

        batch_op.add_column(
            sa.Column(
                'provider_result_code',
                sa.String(length=30),
                nullable=True
            )
        )

        batch_op.add_column(
            sa.Column(
                'provider_result_description',
                sa.Text(),
                nullable=True
            )
        )

        batch_op.add_column(
            sa.Column(
                'verified_at',
                sa.DateTime(timezone=True),
                nullable=True
            )
        )

        batch_op.create_unique_constraint(
            'uq_payments_provider_receipt_number',
            ['provider_receipt_number']
        )

        batch_op.create_unique_constraint(
            'uq_payments_provider_checkout_request_id',
            ['provider_checkout_request_id']
        )


def downgrade():
    with op.batch_alter_table('payments', schema=None) as batch_op:
        batch_op.drop_constraint(
            'uq_payments_provider_checkout_request_id',
            type_='unique'
        )

        batch_op.drop_constraint(
            'uq_payments_provider_receipt_number',
            type_='unique'
        )

        batch_op.drop_column('verified_at')
        batch_op.drop_column('provider_result_description')
        batch_op.drop_column('provider_result_code')
        batch_op.drop_column('provider_receipt_number')
        batch_op.drop_column('provider_merchant_request_id')
        batch_op.drop_column('provider_checkout_request_id')
        batch_op.drop_column('payer_phone')
"""
django-import-export resources for CSV import/export of products and variants.
Allows the client to bulk-add products via spreadsheet.
"""
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget
from .models import Product, ProductVariant, Category


class ProductResource(resources.ModelResource):
    category = fields.Field(
        column_name='category',
        attribute='category',
        widget=ForeignKeyWidget(Category, field='name'),
    )

    class Meta:
        model = Product
        fields = (
            'id', 'name', 'name_en', 'name_mr',
            'description', 'description_en', 'description_mr',
            'category', 'base_price', 'sale_price',
            'sale_start', 'sale_end',
            'is_active', 'is_featured', 'is_new_arrival',
        )
        export_order = fields
        import_id_fields = ['id']


class ProductVariantResource(resources.ModelResource):
    product = fields.Field(
        column_name='product',
        attribute='product',
        widget=ForeignKeyWidget(Product, field='name'),
    )

    class Meta:
        model = ProductVariant
        fields = (
            'id', 'product', 'sku', 'size', 'color',
            'color_code', 'stock', 'price_override',
        )
        export_order = fields
        import_id_fields = ['id']

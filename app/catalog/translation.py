"""
django-modeltranslation registration for catalog models.
Enables bilingual content (English + Marathi) for Category and Product.
"""
from modeltranslation.translator import translator, TranslationOptions
from .models import Category, Product


class CategoryTranslationOptions(TranslationOptions):
    fields = ('name', 'description')


class ProductTranslationOptions(TranslationOptions):
    fields = ('name', 'description')


translator.register(Category, CategoryTranslationOptions)
translator.register(Product, ProductTranslationOptions)

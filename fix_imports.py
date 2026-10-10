with open(r'e:\Siddhivinayak_collection-main\app\orders\views.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if line.startswith('from django.shortcuts import render'):
        # In case it's messed up from before
        pass
    elif line.startswith('from django.db.models import F, redirect, get_object_or_404'):
        pass
    else:
        new_lines.append(line)

# Insert correct imports at the top
correct_imports = [
    "from django.shortcuts import render, redirect, get_object_or_404\n",
    "from django.db.models import F\n"
]

final_lines = correct_imports + [l for l in new_lines if not l.startswith('from django.shortcuts') and not l.startswith('from django.db.models import F')]

with open(r'e:\Siddhivinayak_collection-main\app\orders\views.py', 'w', encoding='utf-8') as f:
    f.writelines(final_lines)

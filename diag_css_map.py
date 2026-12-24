import re

TP = 'frontend/src/views/TabelPrint.vue'
with open(TP, 'r', encoding='utf-8') as f:
    src = f.read()

m = re.search(r'<style[^>]*>(.*?)</style>', src, re.DOTALL)
css = m.group(1) if m else ''

print("=== CSS-правила с font-size (селектор -> font-size) ===")
for sel, body in re.findall(r'([^{}]+)\{([^}]*)\}', css):
    fs = re.findall(r'font-size\s*:\s*([^;]+)', body)
    if fs:
        print(f"  {' '.join(sel.split())}  =>  {fs}")

print("\n=== Классы ячеек в шаблоне (td/th class) ===")
for mm in re.finditer(r'<(td|th)[^>]*class="([^"]*)"', src):
    print(f"  {mm.group(1)} class=\"{mm.group(2)}\"")

print("\n=== printSettings: какие ключи реально есть ===")
for mm in re.finditer(r'(font_fioЫ|font_table|font_summary|width_fio_coef|zebra_color|row_height_coef|coef_summary|width_summary_base)', src):
    pass  # просто чтобы не упало
import collections
keys = collections.Counter(re.findall(r'(font_fio|font_table|font_summary)', src))
print("  ", dict(keys))
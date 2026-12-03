import re

def checks(order,state):
 patterns=[
 [('html',r'<header\b'),('html',r'<main\b'),('html',r'<footer\b.*?<h1\b|<h1\b.*?<footer\b'),('css',r'--accent\s*:'),('css',r'display\s*:\s*grid.*?@media\s*\(\s*max-width\s*:\s*600px')],
 [('javascript',r'async\s+function\s+load\s*\('),('javascript',r'await\s+fetch\s*\(\s*["\']/api/items["\']'),('javascript',r'await\s+\w+\.json\s*\('),('javascript',r'addEventListener\s*\(\s*["\']click'),('javascript',r'\.textContent\s*=')],
 [('typescript',r'interface\s+Product\s*\{'),('typescript',r'\bid\s*:\s*number'),('typescript',r'\bname\s*:\s*string'),('typescript',r'\bprice\s*:\s*number'),('typescript',r'function\s+total\s*\(\s*\w+\s*:\s*Product\[\]\s*\)\s*:\s*number')],
 [('jsx',r'\bcreateContext\s*\('),('jsx',r'\buseContext\s*\('),('jsx',r'\buseState\s*\('),('jsx',r'<BrowserRouter\b'),('jsx',r'<Route\b')],
 [('html',r'<form\b'),('html',r'<label\b[^>]*for=["\']email["\']'),('html',r'<input\b(?=[^>]*id=["\']email["\'])(?=[^>]*type=["\']email["\'])[^>]*required'),('html',r'<button\b[^>]*type=["\']submit["\']'),('html',r'aria-live=["\']polite["\']')]
 ][order-1]
 return [bool(re.search(pattern,state.get(field,''),re.I|re.S)) for field,pattern in patterns]

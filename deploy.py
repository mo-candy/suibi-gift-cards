# -*- coding: utf-8 -*-
"""一键纯净构建并部署到 Cloudflare Pages（只发布正式产物，绝不上传 src/ 原图）。

用法：
  python deploy.py            # 构建 + 纯净打包 + 部署上线
  python deploy.py --no-build # 跳过重新编码，直接部署当前产物

环境变量（可选）：
  CF_PAGES_PROJECT  Cloudflare Pages 项目名（默认 suibi-gift-cards）
  SUIBI_NODE        自定义 Node 20+ 可执行文件路径
  SUIBI_WRANGLER    自定义 wrangler cli.js 路径
"""
import os, sys, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, '_dist')
PROJECT = os.environ.get('CF_PAGES_PROJECT', 'suibi-gift-cards')


def resolve_wrangler_cmd():
    custom_node = os.environ.get('SUIBI_NODE', '').strip()
    custom_wrangler = os.environ.get('SUIBI_WRANGLER', '').strip()
    if custom_node and custom_wrangler and os.path.exists(custom_node) and os.path.exists(custom_wrangler):
        return [custom_node, custom_wrangler]
    wrangler_bin = shutil.which('wrangler')
    if wrangler_bin:
        return [wrangler_bin]
    npx_bin = shutil.which('npx')
    if npx_bin:
        return [npx_bin, 'wrangler']
    raise SystemExit('未找到 wrangler 或 npx，请先安装 Node.js 20+ 或运行 npm i -g wrangler。')


if '--no-build' not in sys.argv:
    if os.path.exists(os.path.join(HERE, 'src', 'items.json')):
        print('==> 1/3 增量构建站点...')
        subprocess.check_call([sys.executable, os.path.join(HERE, 'build-site.py')])
    else:
        print('==> 1/3 未检测到 src/ 原始素材目录，跳过构建，直接打包现有正式产物...')

print('==> 2/3 打包纯净发布目录 _dist...')
if os.path.exists(DIST):
    shutil.rmtree(DIST)
os.makedirs(DIST, exist_ok=True)
for fn in ('index.html', 'card.html', 'album.html', '_redirects', 'manifest.webmanifest', 'sw.js'):
    src = os.path.join(HERE, fn)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(DIST, fn))
shutil.copytree(os.path.join(HERE, 'assets'), os.path.join(DIST, 'assets'))
n = sum(len(fs) for _, _, fs in os.walk(DIST))
print(f'    纯净产物：{n} 个文件（已排除 src/ 等源码与原图）')

print('==> 3/3 部署到 Cloudflare Pages...')
try:
    cmd = resolve_wrangler_cmd() + [
        'pages', 'deploy', DIST,
        '--project-name=' + PROJECT,
        '--commit-dirty=true',
        '--branch=main',
    ]
    subprocess.check_call(cmd, cwd=HERE)
finally:
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
        print('    已清理临时 _dist 目录')

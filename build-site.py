# -*- coding: utf-8 -*-
"""构建可部署的静态站点（Cloudflare Pages）。

用法：
  python build-site.py             # 增量构建（仅重编码新增或变更的原图，速度快）
  python build-site.py --rebuild   # 全量重建所有 full/thumbs webp 与色系缓存

产出：
  index.html                 全类型视觉素材总集（门类/色系/质感/场合组合筛选 + 纯图墙/详情双视图 + 深色展馆 + 收藏/随机/下载 + 贺卡工坊入口）
  assets/gallery-meta.json   轻量元数据索引（供 card.html 互动贺卡工坊随时切换全部 839 张封面）
  assets/full/*.webp         压缩后的大图（最长边 1200）
  assets/thumbs/*.webp       缩略图（最长边 520）
数据源：src/items.json + src/raw + src/legacy + src/fetch_manifest.json
"""
import os, sys, json, glob, shutil, re, colorsys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src')
RAW = os.path.join(SRC, 'raw')
LEGACY = os.path.join(SRC, 'legacy')
FULL = os.path.join(HERE, 'assets', 'full')
THUMB = os.path.join(HERE, 'assets', 'thumbs')
META_JSON = os.path.join(HERE, 'assets', 'gallery-meta.json')
COLOR_CACHE_PATH = os.path.join(SRC, 'color_cache.json')
MANIFEST_PATH = os.path.join(SRC, 'fetch_manifest.json')
WB_ROOT = os.environ.get('SUIBI_WB_ROOT', HERE)
REBUILD = '--rebuild' in sys.argv

for d in (FULL, THUMB, LEGACY):
    os.makedirs(d, exist_ok=True)

items = json.load(open(os.path.join(SRC, 'items.json'), encoding='utf-8'))
manifest = json.load(open(MANIFEST_PATH, encoding='utf-8')) if os.path.exists(MANIFEST_PATH) else {}
color_cache = {}
if not REBUILD and os.path.exists(COLOR_CACHE_PATH):
    try:
        color_cache = json.load(open(COLOR_CACHE_PATH, encoding='utf-8'))
    except Exception:
        color_cache = {}

OLD_SECTIONS = [
    ('c1', '一、材质手作（首批 4 款）', '有真实触感的手作材质，最像“亲手做的东西”。', 'cover'),
    ('c2', '二、手作温度（新生成 4 款）', '纸与布的精细工艺，层次细腻，适合表达心意。', 'cover'),
    ('c3', '三、艺术绘画（新生成 4 款）', '绘画与版画质感，气质雅致，适合长辈或正式场合。', 'cover'),
    ('c4', '四、首批油画水粉（对照，已用于现有合集）', '之前那批统一油画风插画，供你对比风格差异。', 'cover'),
    ('c8', '五、高级质感（补齐 4 款）', '透光、金属与皮具材质，视觉冲击强，适合正式或贵重的心意。', 'cover'),
    ('c9', '六、其他类型（新生成 8 款）', '国风传统工艺与现代表现手法，风格跨度最大。', 'cover'),
    ('c10', '七、更多类型（新生成 12 款）', '手作、东方工艺与趣味风格，进一步拉开差异。', 'cover'),
    ('c5', '八、开源方案自带插画素材', 'MIT 开源贺卡方案自带的示例插画，可直接做成贺卡。', 'cover'),
    ('c6', '九、其他项目预览图', '此前调研过的其他开源项目画面，供横向参考。', 'ref'),
    ('c7', '十、参考截图（在线贺卡与样例卡实拍）', '调研过程中实际截取的画面，用于判断质感。', 'ref'),
]

FAM_SECTIONS = [
    ('photo', '十一、摄影与胶片', '拍立得、黑白胶片、双重曝光、湿版、星轨等摄影语言。'),
    ('art', '十二、艺术流派', '装饰艺术、新艺术、构成主义、印象派、点彩、欧普等绘画流派。'),
    ('illo', '十三、插画技法', '绘本、蜡笔、彩铅、粉笔、钢笔、漫画、赛璐璐、涂鸦等插画表现。'),
    ('east', '十四、东方传统', '敦煌壁画、唐三彩、青铜器、玉雕、宋式美学、月份牌、木版年画、唐卡。'),
    ('world', '十五、世界工艺', '波斯细密画、伊斯兰纹样、土耳其马赛克、澳洲原住民、拜占庭马赛克、凯尔特结、希腊陶瓶、埃及壁画、和纸、韩纸、漆画、蜡染。'),
    ('craft', '十六、手作工艺', '麦秆画、蛋壳镶嵌、贝壳拼贴、木片年轮、石头彩绘、沙画、糖画。'),
    ('textile', '十七、织绣布艺', '云锦、缂丝、刺绣、蓝印花布、珠绣、亮片绣、丝带绣、绒绣、抽纱、丝绒、贴布绣、织带。'),
    ('ceramic', '十八、陶瓷与金属', '釉下彩、窑变、紫砂、黑陶、琉璃、料器、铜雕、铁艺、锡器、金箔画、金属蚀刻、珐琅徽章。'),
    ('print', '十九、印刷与纸品', '活字、凸版、丝网、孔版、邮票、纸币雕版、藏书票、扑克、塔罗、古地图、蓝图、植物图鉴。'),
    ('digital', '二十、数字与潮流', '故障艺术、全息镭射、低多边形、等距视角、蒸汽波、赛博朋克、蒸汽朋克、孟菲斯、极光、荧光、渐变、玻璃拟态。'),
    ('nature', '二十一、自然标本', '蝴蝶标本、贝壳、羽毛、压叶、种子果实、苔藓、蘑菇、水晶、琥珀、化石、永生花、多肉。'),
    ('food', '二十二、食物与甜点', '翻糖、巧克力、拉糖、马卡龙、水信玄饼、面包、拿铁、花茶、寿司、冰淇淋、糖果、水果。'),
    ('object', '二十三、器物与风格', '巴洛克、洛可可、哥特、侘寂、北欧、工业、中式园林、八音盒、怀表、相机、留声机、热气球。'),
    ('festive', '二十四、节日庆典', '圣诞、新年、情人节、母亲节、父亲节、毕业、中秋、端午、元宵等节庆主题。'),
    ('bond', '二十五、情感关系', '牵手、拥抱、挚友、恋人、亲子、祖孙、婚礼、新生儿等人物情感。'),
    ('landscape', '二十六、旅行风景', '雪山、沙漠、海岛、森林、樱花、极地、城市夜景、星空、海洋、瀑布。'),
    ('animal', '二十七、萌宠动物', '猫、狗、兔、梅花鹿、狐狸、鸟、锦鲤、松鼠、刺猬、天鹅、熊猫、马。'),
    ('sky', '二十八、天象天气', '彩虹、日出、云海、雾凇、流星雨、闪电、雪花、雨滴、晚霞、月相、风暴云。'),
    ('fantasy', '二十九、梦幻童话', '独角兽、龙、凤凰、精灵、魔法森林、星空鲸鱼、飞屋、糖果屋、月亮船。'),
    ('retro', '三十、复古印刷品', '海报、老照片、报纸、杂志、唱片封套、旅行贴纸、车票、明信片、登机牌。'),
    ('music', '三十一、音乐', '钢琴、吉他、小提琴、鼓、竖琴、乐谱、手风琴、麦克风、音符、磁带。'),
    ('vehicle', '三十二、交通', '火车、帆船、飞机、自行车、老爷车、地铁、缆车、马车、轮船、火箭、摩托、雪橇。'),
    ('arch', '三十三、建筑', '教堂、城堡、灯塔、风车、石桥、摩天楼、四合院、窑洞、古塔、拱廊、钟楼。'),
    ('solar', '三十四、二十四节气', '立春、惊蛰、清明、谷雨、立夏、芒种、夏至、立秋、白露、霜降、立冬、大寒。'),
    ('interior', '三十五、室内', '书房、厨房、客厅、阁楼、阳台、咖啡馆、图书馆、剧场、卧室、画室、茶室。'),
    ('fashion', '三十六、服饰', '礼服、旗袍、汉服、帽子、鞋子、胸针、围巾、手套、纽扣、凤冠、面具、香水。'),
    ('sport', '三十七、运动', '篮球、足球、网球、滑雪、冲浪、跑步、瑜伽、骑行、登山、游泳、舞蹈、赛车。'),
    ('letter', '三十八、书信纸品', '手写信笺、火漆、书签、篆刻、碑拓、喜帖、请柬、贺年卡、信封、手账、羽毛笔、墨水瓶。'),
    ('scifi', '三十九、科幻太空', '空间站、行星、登月、火箭、宇航员、星际飞船、火星基地、机器人、虫洞、卫星、外星花园、银河。'),
    ('tech', '四十、科技未来', '芯片电路、未来城市、全息界面、机械臂、无人机、虚拟现实、数据流、3D打印、智能家居、量子计算、机械心脏、网络星图。'),
    ('minimal', '四十一、极简几何', '圆与线、单色渐变、几何拼贴、留白构图、网格秩序、弧线韵律、一点红、折纸几何、线条山水、圆点韵律、光影分割、单线花。'),
    ('pixel', '四十二、像素游戏', '像素日落、森林、小猫、城堡、飞船、城市、爱心、农场、海洋、雪山、礼物、篝火。'),
    ('papercut', '四十三、剪纸纸艺', '剪纸窗花、皮影、立体纸雕、纸艺花束、千纸鹤、剪纸生肖、纸灯笼、纸艺城堡、剪纸蝴蝶、立体贺卡、纸艺海浪、纸艺星空。'),
    ('lineart', '四十四、黑白线稿', '钢笔速写、铅笔素描、白描人物、铜版蚀刻、建筑线稿、植物线稿、城市线稿、动物线稿、星座线稿、一笔爱心、山川线稿、咖啡线稿。'),
    ('ink', '四十五、水墨国画', '泼墨山水、墨竹、写意荷花、烟雨江南、青绿山水、墨金山水、水墨人物、墨梅、写意游鱼、山水长卷、禅意留白、水墨花鸟。'),
    ('flora', '四十六、花卉植物', '牡丹、绣球、兰花、玫瑰、向日葵、薰衣草、郁金香、梅花、蕨类、荷叶、樱花、多肉组合。'),
    ('toy', '四十七、玩具童年', '木马、积木塔、泰迪熊、风筝、气球、陀螺、拼图、纸飞机、泡泡、玩偶屋、铁皮玩具、玻璃弹珠。'),
    ('wellness', '四十八、疗愈禅意', '曼陀罗、颂钵、禅石、冥想、芳疗、烛光、茶席、晨光瑜伽、呼吸光、森林浴、温泉、晚安月。'),
    ('zodiac', '四十九、星座神话', '十二星座主题插画：白羊到双鱼，配星图与星座连线。'),
    ('micro', '五十、微观世界', '雪花显微、叶脉、水滴、蝴蝶翅膀、昆虫复眼、细胞、晶体生长、花粉、沙粒、冰晶、晨露、矿物切片。'),
    ('birthday', '五十一、生日派对', '蛋糕、蜡烛、礼物盒、彩带、派对帽、气球拱门、贺卡、蛋糕切片、许愿、花束、糖果罐、桌景。'),
    ('school', '五十二、校园时光', '课桌、黑板、书包、跑道、毕业帽、图书馆、课间、实验课、美术课、音乐教室、林荫道、毕业合影。'),
    ('job', '五十三、职业百态', '医生、教师、厨师、程序员、快递员、消防员、农民、设计师、建筑工人、咖啡师、摄影师、飞行员。'),
    ('ocean', '五十四、海洋生物', '水母、珊瑚礁、海龟、鲸鲨、章鱼、海马、热带鱼、深海鮟鱇、海星、鲸鱼、潜水员、海豚。'),
    ('drink', '五十五、饮品', '咖啡拉花、奶茶、鲜榨果汁、葡萄酒、啤酒、茶汤、汽水、椰子水、抹茶、鸡尾酒、热可可、柠檬水。'),
    ('farm', '五十六、田园农事', '稻田、麦浪、牧场、葡萄园、茶园、渔船、柴火灶、篱笆小屋、果园、稻草人、晒谷场、丰收。'),
    ('street', '五十七、市井街巷', '夜市、菜市场、书店街、老巷弄、骑楼街、灯笼街、咖啡街、雨巷、早点摊、杂货铺、街角花店、天台夜景。'),
    ('calligraphy', '五十八、书法题字', '楷书、行书、草书、隶书、篆书、对联、匾额、扇面、砚台、毛笔、题字、书法卷轴。'),
    ('zodiaccn', '五十九、十二生肖', '鼠、牛、虎、兔、龙、蛇、马、羊、猴、鸡、狗、猪。'),
    ('auspicious', '六十、吉祥纹样', '如意、寿桃、葫芦、中国结、蝙蝠纹、祥云、莲花纹、回纹、锦鲤、团花纹、铜钱纹、吉祥灯笼。'),
    ('gothic', '六十一、暗黑哥特', '南瓜灯、幽灵、蝙蝠、蜘蛛网、古堡、乌鸦、骷髅、魔法药水、枯树、黑猫、烛台、墓园。'),
    ('clay', '六十二、3D黏土潮玩', '黏土小人、盲盒手办、黏土动物、黏土食物、黏土植物、3D卡通、黏土场景、软萌团子、黏土交通、黏土云朵、黏土礼物、黏土星球。'),
    ('miss', '六十三、思念远方', '站台、背影、远帆、雁阵、漂流瓶、归途、窗外、旧照、远山、灯塔、长椅、信箱。'),
    ('glass', '六十四、彩色玻璃', '教堂彩窗、玻璃球、吹制玻璃、万花筒、玻璃风铃、玻璃灯、马赛克、冰花玻璃、彩色玻璃瓶、吊灯、玻璃鱼、玻璃花。'),
    ('insect', '六十五、昆虫世界', '萤火虫、蜜蜂、蜻蜓、瓢虫、蝴蝶、蚂蚁、蜘蛛、蝉、螳螂、蜗牛、灯笼草、甲虫。'),
    ('emoji', '六十六、表情情绪', '开心、惊讶、害羞、生气、困倦、感动、大笑、思考、爱心眼、鼓掌、加油、晚安。'),
    ('jewelry', '六十七、珠宝首饰', '项链、戒指、耳环、手链、胸针、发簪、玉佩、王冠、宝石、珍珠、手镯、珠宝盒。'),
    ('anime', '六十八、动漫二次元', '樱花电车站、仲夏云海、星空夜班车、海堤落日、魔法森林屋、校园天台、雨夜霓虹、魔法书塔、国漫云端阁、机甲落日港、花火夏夜。'),
    ('landmark', '六十九、世界名城地标', '巴黎铁塔、京都鸟居、威尼斯运河、圣托里尼、万里长城、故宫初雪、埃及金字塔、富士樱花湖、极光渔村、阿尔卑斯、泰姬陵、曼哈顿。'),
    ('guochao', '七十、国潮仙侠戏曲', '京剧花旦、瑞狮纳福、仙山琼阁、御剑云海、敦煌飞天、青花龙纹、江湖客栈、金鳞麒麟、皮影戏台、烟雨乌篷、上元灯会、竹林抚琴。'),
    ('cnfood', '七十一、中华美食烟火', '九宫格火锅、广式早茶、团圆水饺、流心月饼、手工拉面、冰糖葫芦、北京烤鸭、蟹粉小笼、端午鲜粽、桂花汤圆、茶点果子、烟火烧烤。'),
    ('abstract', '七十二、抽象流体纹理', '鎏金大理石、莫兰迪几何、棱镜光晕、暖金丝绸波、液态水银、水彩晨雾、极光丝带、磨砂玻璃光、彩墨扩散、折纸光影、油画肌理、星云丝绒。'),
    ('wildlife', '七十三、野生与史前动物', '草原雄狮、象群迁徙、帝企鹅、桉树考拉、长颈鹿、极光北极熊、雪豹、火烈鸟、丛林霸王龙、翼龙、夕阳腕龙、月夜雪狼。'),
    ('miniature', '七十四、3D微缩世界', '微缩旧书店、玻璃生态瓶、甜品屋、树屋工坊、灯塔孤岛、京都茶室、天文台、拉面摊、花房温室、蒸汽车站、珊瑚海底城、冬日滑雪屋。'),
    ('blessing', '七十五、实用场景祝福', '中式囍庆、新娘捧花、乔迁新居、开业大吉、金榜题名、早日康复、新生儿摇篮、惬意退休、步步高升、举杯同庆、周年烛光、平安顺遂。'),
]

# 7 个一级视觉门类分组（覆盖全部 75 个分区）
GROUPS = [
    ('style', '绘画与流派', ['c3', 'c4', 'art', 'illo', 'anime', 'ink', 'lineart', 'calligraphy', 'minimal', 'abstract', 'gothic', 'retro']),
    ('craft', '手作与材质', ['c1', 'c2', 'c8', 'c9', 'c10', 'craft', 'textile', 'ceramic', 'print', 'papercut', 'glass', 'letter', 'jewelry']),
    ('culture', '东方与世界', ['east', 'world', 'guochao', 'solar', 'zodiaccn', 'auspicious', 'zodiac', 'landmark']),
    ('nature', '自然与生物', ['landscape', 'sky', 'nature', 'flora', 'animal', 'wildlife', 'ocean', 'insect', 'micro', 'photo']),
    ('life', '生活与人文', ['food', 'cnfood', 'drink', 'interior', 'arch', 'street', 'farm', 'fashion', 'music', 'vehicle', 'sport', 'school', 'job', 'object', 'toy']),
    ('trend', '3D潮流与科幻', ['digital', 'scifi', 'tech', 'pixel', 'clay', 'miniature', 'fantasy', 'emoji']),
    ('occasion', '节庆祝福与参考', ['festive', 'birthday', 'blessing', 'bond', 'miss', 'wellness', 'c5', 'c6', 'c7']),
]

# 7 大主色系定义（色系圆点筛选）
COLORS = [
    ('warm', '赤橙暖调', '#d95b43'),
    ('gold', '鎏金琥珀', '#d4a24c'),
    ('green', '森系青绿', '#4f9a78'),
    ('blue', '靛蓝梦幻', '#4a7eb5'),
    ('pink', '粉紫浪漫', '#c76ba1'),
    ('dark', '暗夜深邃', '#2e3240'),
    ('mono', '素雅留白', '#c7bfb3'),
]

# 5 大视觉质感来源
MEDIUMS = [
    ('ai', 'AI 插画绘本'),
    ('photo', '摄影实拍'),
    ('museum', '博物典藏'),
    ('3d', '3D潮玩微缩'),
    ('abstract', '抽象与极简'),
]

SEC_TO_GROUP = {}
for gid, _, sids in GROUPS:
    for sid in sids:
        SEC_TO_GROUP[sid] = gid


def classify_medium(it, no):
    sec = it.get('sec') or it.get('fam') or ''
    if sec in ('abstract', 'minimal', 'lineart'):
        return 'abstract'
    if sec in ('clay', 'miniature', 'emoji'):
        return '3d'
    mf = manifest.get(no)
    if mf:
        prov = mf.get('provider', '')
        if prov == 'cleveland_cc0':
            return 'museum'
        if prov in ('wikimedia', 'flickr_public'):
            if sec in ('calligraphy', 'east', 'world', 'auspicious'):
                return 'museum'
            return 'photo'
        if prov.startswith('wallhaven'):
            if sec in ('anime', 'guochao', 'gothic', 'fantasy', 'scifi', 'digital'):
                return 'ai'
            return 'photo'
    if sec == 'photo':
        return 'photo'
    if sec in ('east', 'calligraphy', 'ink', 'world'):
        return 'museum'
    if sec in ('toy', 'digital'):
        return '3d'
    return 'ai'


def extract_color(im):
    """基于加权 HSV 主色聚类，返回 (color_bucket, dominant_hex)。"""
    small = im.resize((48, 64), Image.BILINEAR)
    pxs = list(small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata())
    n = len(pxs)
    # 统计亮度、饱和度分布，优先用有色彩像素判断主色相
    total_v = 0.0
    total_s = 0.0
    bins = {'warm': 0.0, 'gold': 0.0, 'green': 0.0, 'blue': 0.0, 'pink': 0.0}
    bin_rgb = {k: [0.0, 0.0, 0.0, 0.0] for k in bins}
    all_rgb = [0.0, 0.0, 0.0]
    dark_cnt = 0
    for r, g, b in pxs:
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        deg = h * 360.0
        total_v += v
        total_s += s
        all_rgb[0] += r
        all_rgb[1] += g
        all_rgb[2] += b
        if v < 0.28:
            dark_cnt += 1
        if s >= 0.22 and v >= 0.18:
            w = (s ** 1.3) * (0.4 + 0.6 * v)
            if deg < 34 or deg >= 346:
                k = 'warm'
            elif deg < 68:
                k = 'gold'
            elif deg < 168:
                k = 'green'
            elif deg < 252:
                k = 'blue'
            else:
                k = 'pink'
            bins[k] += w
            bin_rgb[k][0] += r * w
            bin_rgb[k][1] += g * w
            bin_rgb[k][2] += b * w
            bin_rgb[k][3] += w

    mean_v = total_v / n
    mean_s = total_s / n
    dark_ratio = dark_cnt / n

    if dark_ratio > 0.56 and mean_v < 0.34:
        r, g, b = int(all_rgb[0] / n), int(all_rgb[1] / n), int(all_rgb[2] / n)
        return 'dark', '#%02x%02x%02x' % (r, g, b)

    top_k = max(bins, key=bins.get)
    if mean_s < 0.17 or bins[top_k] < n * 0.045:
        r, g, b = int(all_rgb[0] / n), int(all_rgb[1] / n), int(all_rgb[2] / n)
        return ('dark' if mean_v < 0.38 else 'mono'), '#%02x%02x%02x' % (r, g, b)

    wt = bin_rgb[top_k][3] or 1.0
    r = int(min(255, bin_rgb[top_k][0] / wt))
    g = int(min(255, bin_rgb[top_k][1] / wt))
    b = int(min(255, bin_rgb[top_k][2] / wt))
    return top_k, '#%02x%02x%02x' % (r, g, b)


def find_raw(no):
    cands = [p for p in glob.glob(os.path.join(RAW, no + '*'))
             if re.fullmatch(re.escape(no) + r'(_\d+|_nowm)?\.(png|jpe?g|webp)', os.path.basename(p), re.I)]
    if not cands:
        return None
    nowm = [p for p in cands if '_nowm.' in os.path.basename(p).lower()]
    pool = nowm if nowm else cands
    return max(pool, key=os.path.getmtime)


def crop_cover_5x7_clean(im):
    w, h = im.size
    target = 5 / 7
    cur = w / h
    if abs(cur - target) < 0.008:
        return im
    if cur > target:
        nw = max(1, int(round(h * target)))
        left = (w - nw) // 2
        return im.crop((left, 0, left + nw, h))
    nh = max(1, int(round(w / target)))
    top = (h - nh) // 2
    return im.crop((0, top, w, top + nh))


def crop_cover(im, is_nowm=False):
    if is_nowm:
        return crop_cover_5x7_clean(im)
    w, h = im.size
    if (w, h) == (1600, 2400):
        return im.crop((7, 0, 1593, 2220))
    if (w, h) == (1024, 1536):
        return im.crop((0, 0, 1024, 1455))
    if (w, h) in ((864, 1152), (896, 1152), (896, 1200), (768, 1024), (1024, 1365)):
        return crop_cover_5x7_clean(im)
    nh = int(h * 0.925)
    nw = min(w, int(nh * 5 / 7))
    left = (w - nw) // 2
    return im.crop((left, 0, left + nw, nh))


def save_webp(im, path, max_side, q):
    w, h = im.size
    if max(w, h) > max_side:
        s = max_side / max(w, h)
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    im.save(path, 'WEBP', quality=q, method=6)


def process_item(it):
    no = str(it['no'])
    is_fam = bool(it.get('fam'))
    if is_fam:
        src_path = find_raw(no)
        if not src_path:
            return ('missing', no)
        is_nowm = bool(it.get('nowm')) or ('_nowm.' in os.path.basename(src_path).lower())
    else:
        base = os.path.basename(it['src'])
        dst = os.path.join(LEGACY, no + os.path.splitext(base)[1].lower())
        if not os.path.exists(dst):
            orig = os.path.join(WB_ROOT, it['src'].replace('/', os.sep))
            if not os.path.exists(orig):
                return ('missing', no)
            shutil.copyfile(orig, dst)
        src_path = dst
        is_nowm = True

    fname = no + '.webp'
    full_path = os.path.join(FULL, fname)
    thumb_path = os.path.join(THUMB, fname)
    src_mt = os.path.getmtime(src_path)

    need_encode = REBUILD or (not os.path.exists(full_path)) or (not os.path.exists(thumb_path))
    if not need_encode:
        if src_mt > os.path.getmtime(full_path) or src_mt > os.path.getmtime(thumb_path):
            need_encode = True

    cached = color_cache.get(no)
    if need_encode:
        with Image.open(src_path) as raw_im:
            im = raw_im.convert('RGB')
        if is_fam:
            im = crop_cover(im, is_nowm=is_nowm)
        w, h = im.size
        clr, hex_c = extract_color(im)
        save_webp(im, full_path, 1200, 80)
        save_webp(im, thumb_path, 520, 76)
    else:
        with Image.open(thumb_path) as existing:
            if cached and cached.get('mt') == src_mt:
                clr, hex_c = cached['clr'], cached['hex']
            else:
                clr, hex_c = extract_color(existing.convert('RGB'))
        with Image.open(full_path) as full_ex:
            w, h = full_ex.size

    sec = it.get('sec') or it.get('fam')
    out = {
        'no': no,
        'name': it['name'],
        'en': it.get('en', ''),
        'pic': it.get('pic', ''),
        'fx': it.get('fx', ''),
        'occ': it.get('occ', []),
        'ar': '%d/%d' % (w, h),
        'wide': bool(it.get('wide')) or (w / h) > 1.2,
        'src': 'assets/full/' + fname,
        'thumb': 'assets/thumbs/' + fname,
        'sec': sec,
        'grp': SEC_TO_GROUP.get(sec, 'occasion'),
        'med': classify_medium(it, no),
        'clr': clr,
        'hex': hex_c,
        'fam': it.get('fam', ''),
    }
    return ('ok', (out, {'mt': src_mt, 'clr': clr, 'hex': hex_c}))


if REBUILD:
    for d in (FULL, THUMB):
        for fn in os.listdir(d):
            if fn.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                os.remove(os.path.join(d, fn))

missing = []
out_items = []
new_color_cache = {}
with ThreadPoolExecutor(max_workers=min(8, (os.cpu_count() or 4))) as ex:
    for status, payload in ex.map(process_item, items):
        if status == 'missing':
            missing.append(payload)
        else:
            item_out, cache_entry = payload
            out_items.append(item_out)
            new_color_cache[item_out['no']] = cache_entry

json.dump(new_color_cache, open(COLOR_CACHE_PATH, 'w', encoding='utf-8'), ensure_ascii=False)

# 清理孤儿 webp
valid_fnames = {it['no'] + '.webp' for it in out_items}
for d in (FULL, THUMB):
    for fn in os.listdir(d):
        if fn.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')) and fn not in valid_fnames:
            os.remove(os.path.join(d, fn))

sections = []
for sid, title, desc, kind in OLD_SECTIONS:
    sections.append({'id': sid, 'title': title, 'desc': desc, 'kind': kind, 'grp': SEC_TO_GROUP.get(sid, 'occasion')})
for fam, title, desc in FAM_SECTIONS:
    sections.append({'id': fam, 'title': title, 'desc': desc, 'kind': 'cover', 'grp': SEC_TO_GROUP.get(fam, 'occasion')})

counts = {s['id']: sum(1 for i in out_items if i['sec'] == s['id']) for s in sections}
sections = [s for s in sections if counts[s['id']] > 0]
sec_title_map = {s['id']: s['title'] for s in sections}

grp_counts = {gid: sum(1 for i in out_items if i['grp'] == gid) for gid, _, _ in GROUPS}
clr_counts = {cid: sum(1 for i in out_items if i['clr'] == cid) for cid, _, _ in COLORS}
med_counts = {mid: sum(1 for i in out_items if i['med'] == mid) for mid, _ in MEDIUMS}

# 写出轻量化 gallery-meta.json 供 card.html 互动贺卡工坊使用
meta_out = [
    {
        'no': i['no'], 'name': i['name'], 'en': i['en'], 'pic': i['pic'],
        'fx': i['fx'], 'occ': i['occ'], 'src': i['src'], 'thumb': i['thumb'],
        'sec': sec_title_map.get(i['sec'], ''), 'clr': i['clr'], 'hex': i['hex'],
    }
    for i in out_items
]
with open(META_JSON, 'w', encoding='utf-8') as f:
    json.dump(meta_out, f, ensure_ascii=False, separators=(',', ':'))

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#9a5b3c">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>全类型视觉素材总集 · __COUNT__ 张</title>
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="assets/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="stylesheet" href="assets/studio-kit.css">
<script src="assets/studio-kit.js"></script>
<style>
  :root {
    --bg:#f6f2ea; --card:#fffdf9; --ink:#2b2622; --sub:#6d645b; --line:#e4dccf;
    --accent:#9a5b3c; --accent-soft:rgba(154,91,60,.12); --chip:#efe7da;
    --bar-bg:rgba(246,242,234,.93); --note-bg:#fff8ec; --shadow:rgba(60,40,20,.12);
    --thumb-bg:#ece5d8;
  }
  html[data-theme="dark"] {
    --bg:#121316; --card:#1b1d22; --ink:#f0ece4; --sub:#9e9a92; --line:#2c2f37;
    --accent:#d49267; --accent-soft:rgba(212,146,103,.16); --chip:#252830;
    --bar-bg:rgba(18,19,22,.92); --note-bg:#1c1a17; --shadow:rgba(0,0,0,.45);
    --thumb-bg:#22242b;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior:smooth; }
  body { margin:0; padding:30px 26px 90px; background:var(--bg); color:var(--ink);
         font-family:"PingFang SC","Microsoft YaHei","Hiragino Sans GB",system-ui,sans-serif; line-height:1.6;
         transition:background .22s ease, color .22s ease; }
  .wrap { max-width:1400px; margin:0 auto; }
  .hero { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:flex-end; gap:18px; }
  h1 { font-family:"Songti SC","SimSun",Georgia,serif; font-size:32px; margin:0 0 6px; letter-spacing:1px; }
  .lead { color:var(--sub); margin:0; font-size:14.5px; max-width:740px; }
  .cta { display:flex; flex-wrap:wrap; gap:9px; align-items:center; }
  .cta a, .cta button {
    display:inline-flex; align-items:center; gap:6px; padding:9px 16px; border-radius:999px;
    text-decoration:none; font-size:13.5px; font-family:inherit; cursor:pointer;
    border:1px solid var(--accent); color:var(--accent); background:var(--card); transition:all .18s ease;
  }
  .cta a.main { background:var(--accent); color:#fff; }
  html[data-theme="dark"] .cta a.main { color:#161311; font-weight:600; }
  .cta a:hover, .cta button:hover { transform:translateY(-1px); box-shadow:0 8px 18px var(--shadow); }
  .cta button.on { background:var(--accent); color:#fff; }
  html[data-theme="dark"] .cta button.on { color:#161311; font-weight:600; }
  .note { margin:14px 0 0; padding:10px 15px; background:var(--note-bg); border-left:3px solid var(--accent);
          border-radius:4px; font-size:13.5px; color:var(--sub); }

  /* 场景一键选套画册栏 */
  .packs-box { margin:14px 0 0; }
  .packs-head { display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:8px; font-size:12.5px; color:var(--sub); }
  .packs-head b { color:var(--ink); font-size:13px; }
  .packs-list { display:grid; grid-template-columns:repeat(6, minmax(0, 1fr)); gap:9px; }
  .pack-card {
    display:flex; align-items:center; gap:9px; padding:8px 10px; border-radius:11px;
    background:var(--card); border:1px solid var(--line); text-decoration:none; color:var(--ink);
    transition:all .16s ease; min-width:0;
  }
  .pack-card:hover { border-color:var(--accent); transform:translateY(-2px); box-shadow:0 8px 18px var(--shadow); }
  .pack-card img { width:38px; height:50px; object-fit:cover; border-radius:6px; flex:none; background:var(--thumb-bg); }
  .pack-info { min-width:0; }
  .pack-info b { display:block; font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .pack-info span { display:block; font-size:11px; color:var(--sub); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }

  /* 批量多选模式样式 */
  .batch-badge {
    display:none; position:absolute; top:9px; right:9px; z-index:4;
    width:28px; height:28px; border-radius:50%; align-items:center; justify-content:center;
    background:rgba(20,17,15,.55); border:2px solid rgba(255,255,255,.85);
    color:#fff; font-size:13px; font-weight:700; pointer-events:none;
  }
  body.batch-mode .batch-badge { display:flex; }
  body.batch-mode .thumb-acts { display:none; }
  body.batch-mode .thumb { cursor:pointer; }
  body.batch-mode .card.batch-picked { border-color:var(--accent); box-shadow:0 0 0 2px var(--accent), 0 10px 24px var(--shadow); }
  body.batch-mode .card.batch-picked .batch-badge { background:var(--accent); border-color:#fff; }

  .batch-bar {
    position:fixed; left:50%; bottom:calc(16px + env(safe-area-inset-bottom, 0px)); transform:translateX(-50%);
    z-index:65; display:none; align-items:center; gap:10px; flex-wrap:wrap; justify-content:center;
    max-width:calc(100vw - 24px); padding:10px 16px; border-radius:999px;
    background:rgba(24,20,18,.94); backdrop-filter:blur(12px); color:#f6efe5;
    border:1px solid rgba(214,147,100,.55); box-shadow:0 16px 38px rgba(0,0,0,.45); font-size:13px;
  }
  .batch-bar.on { display:flex; }
  .batch-bar button {
    padding:6px 13px; border-radius:999px; border:1px solid rgba(255,244,230,.22);
    background:rgba(255,255,255,.08); color:#f6efe5; font-size:12.5px; cursor:pointer; font-family:inherit;
  }
  .batch-bar button.primary { background:#d69364; color:#181311; border-color:#d69364; font-weight:700; }

  /* 吸顶筛选控制台 */
  .toolbar {
    position:sticky; top:0; z-index:30; margin:18px -12px 0; padding:13px 16px;
    background:var(--bar-bg); backdrop-filter:blur(12px);
    border-bottom:1px solid var(--line); border-radius:0 0 12px 12px;
  }
  .row-bar { display:flex; flex-wrap:wrap; gap:8px 12px; align-items:center; justify-content:space-between; }
  .row-bar + .row-bar { margin-top:9px; padding-top:9px; border-top:1px dashed var(--line); }

  .groups { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
  .groups button {
    border:1px solid var(--line); background:var(--card); color:var(--ink); padding:6px 13px;
    border-radius:999px; font-size:13.5px; font-weight:500; cursor:pointer; font-family:inherit; transition:all .15s;
  }
  .groups button:hover { border-color:var(--accent); color:var(--accent); }
  .groups button.on { background:var(--accent); color:#fff; border-color:var(--accent); }
  html[data-theme="dark"] .groups button.on { color:#161311; font-weight:600; }
  .groups button i { font-style:normal; opacity:.68; margin-left:4px; font-size:11.5px; }

  .view-ctrls { display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
  .pill-btn {
    border:1px solid var(--line); background:var(--card); color:var(--ink); padding:6px 12px;
    border-radius:999px; font-size:12.5px; cursor:pointer; font-family:inherit; display:inline-flex; align-items:center; gap:5px;
  }
  .pill-btn:hover { border-color:var(--accent); color:var(--accent); }
  .pill-btn.on { background:var(--ink); color:var(--bg); border-color:var(--ink); }

  /* 色系圆点与质感筛选 */
  .color-row { display:flex; flex-wrap:wrap; gap:7px; align-items:center; }
  .bar-label { font-size:12px; color:var(--sub); margin-right:2px; font-weight:500; }
  .clr-dot {
    display:inline-flex; align-items:center; gap:5px; padding:4px 10px 4px 6px; border-radius:999px;
    border:1px solid var(--line); background:var(--card); color:var(--sub); font-size:12.5px; cursor:pointer; font-family:inherit;
    transition:all .15s;
  }
  .clr-dot .sw { width:14px; height:14px; border-radius:50%; display:inline-block; box-shadow:inset 0 0 0 1px rgba(0,0,0,.18); }
  .clr-dot .sw.rainbow { background:conic-gradient(#d95b43,#d4a24c,#4f9a78,#4a7eb5,#c76ba1,#d95b43); }
  .clr-dot:hover { border-color:var(--accent); color:var(--ink); }
  .clr-dot.on { border-color:var(--accent); background:var(--accent-soft); color:var(--ink); font-weight:600; }
  .clr-dot i { font-style:normal; opacity:.6; font-size:11px; }

  .filters { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
  .filters .sep { width:1px; height:16px; background:var(--line); margin:0 3px; }
  .filters button {
    border:1px solid var(--line); background:var(--card); color:var(--sub); padding:4px 11px;
    border-radius:999px; font-size:12.5px; cursor:pointer; font-family:inherit;
  }
  .filters button.on { background:var(--ink); color:var(--bg); border-color:var(--ink); }
  .filters button i { font-style:normal; opacity:.62; margin-left:4px; font-size:11px; }

  .search-wrap { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
  .search-wrap input {
    width:240px; max-width:100%; padding:6px 13px; border:1px solid var(--line); border-radius:999px;
    background:var(--card); color:var(--ink); font-size:13px; font-family:inherit; outline:none;
  }
  .search-wrap input:focus { border-color:var(--accent); }
  .hit { font-size:12.5px; color:var(--sub); white-space:nowrap; }
  .hit b { color:var(--accent); }
  .reset-btn {
    border:none; background:transparent; color:var(--accent); font-size:12.5px; cursor:pointer;
    text-decoration:underline; padding:3px 5px; font-family:inherit; display:none;
  }
  .reset-btn.show { display:inline-block; }

  /* 收藏条 */
  .fav-bar {
    display:none; margin-top:12px; padding:10px 14px; background:var(--note-bg); border:1px solid var(--line);
    border-radius:10px; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; font-size:13px;
  }
  .fav-bar.show { display:flex; }
  .fav-bar .acts { display:flex; gap:8px; flex-wrap:wrap; }
  .fav-bar button {
    border:1px solid var(--accent); background:var(--card); color:var(--accent); padding:5px 12px;
    border-radius:999px; font-size:12.5px; cursor:pointer; font-family:inherit;
  }
  .fav-bar button.primary { background:var(--accent); color:#fff; }

  /* 二级分区导航 */
  .nav-box { margin:14px 0 0; padding:11px 14px; background:var(--card); border:1px solid var(--line); border-radius:10px; }
  .nav-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:7px; font-size:12.5px; color:var(--sub); }
  .nav-head button { border:none; background:var(--chip); color:var(--ink); padding:3px 10px; border-radius:999px; font-size:12px; cursor:pointer; font-family:inherit; }
  .nav { display:flex; flex-wrap:wrap; gap:6px 8px; font-size:12.5px; }
  .nav.collapsed { max-height:66px; overflow:hidden; }
  .nav a { color:var(--sub); text-decoration:none; padding:2px 9px; border-radius:999px; background:var(--chip); transition:all .15s; }
  .nav a:hover { color:#fff; background:var(--accent); }
  .nav a i { font-style:normal; opacity:.6; margin-left:4px; font-size:11px; }

  section[data-sec] { scroll-margin-top:185px; }
  h2 { font-family:"Songti SC","SimSun",Georgia,serif; font-size:20px; margin:34px 0 4px; padding-bottom:7px;
       border-bottom:1px solid var(--line); display:flex; align-items:baseline; gap:10px; }
  h2 .sec-cnt { font-family:system-ui,sans-serif; font-size:12.5px; font-weight:normal; color:var(--sub); }
  .sec-desc { color:var(--sub); font-size:13.5px; margin:0 0 15px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(232px,1fr)); gap:19px; }

  /* 纯图画廊墙视图 */
  body.wall-mode .grid { grid-template-columns:repeat(auto-fill,minmax(196px,1fr)); gap:12px; }
  body.wall-mode .card { border-radius:9px; border-color:transparent; background:transparent; }
  body.wall-mode .card .body { display:none; }
  body.wall-mode .thumb { border-radius:9px; overflow:hidden; }
  body.wall-mode .wall-cap {
    display:flex; position:absolute; left:0; right:0; bottom:0; padding:26px 10px 9px;
    background:linear-gradient(to top, rgba(16,14,12,.86), rgba(16,14,12,0));
    color:#fff; align-items:flex-end; justify-content:space-between; gap:6px;
    opacity:0; transition:opacity .18s ease;
  }
  body.wall-mode .card:hover .wall-cap { opacity:1; }
  .wall-cap { display:none; }
  .wall-cap span { font-size:13px; font-weight:500; text-shadow:0 1px 4px rgba(0,0,0,.6); }
  .wall-cap a {
    font-size:11.5px; padding:3px 9px; border-radius:999px; background:rgba(212,146,103,.92);
    color:#161210; text-decoration:none; font-weight:600; white-space:nowrap;
  }

  .card {
    background:var(--card); border:1px solid var(--line); border-radius:10px; overflow:hidden;
    display:flex; flex-direction:column; transition:transform .18s ease, box-shadow .18s ease;
    content-visibility:auto; contain-intrinsic-size:235px 435px;
  }
  .card:hover { transform:translateY(-3px); box-shadow:0 10px 26px var(--shadow); }
  .card.wide { grid-column:span 2; }
  .thumb { display:block; position:relative; background:var(--thumb-bg); cursor:zoom-in; }
  .thumb img { display:block; width:100%; height:100%; object-fit:cover; }
  .no {
    position:absolute; top:9px; left:9px; background:rgba(24,20,17,.74); color:#fff; font-size:11.5px;
    padding:3px 8px; border-radius:999px; letter-spacing:.4px; display:inline-flex; align-items:center; gap:5px;
  }
  .no .dot { width:8px; height:8px; border-radius:50%; display:inline-block; box-shadow:0 0 0 1px rgba(255,255,255,.45); }
  .thumb-acts { position:absolute; top:9px; right:9px; display:flex; gap:6px; }
  .fav-btn, .make-mini {
    height:29px; border-radius:999px; border:none; background:rgba(24,20,17,.62); color:#fff;
    cursor:pointer; display:inline-flex; align-items:center; justify-content:center; transition:all .15s; text-decoration:none;
  }
  .fav-btn { width:29px; font-size:14px; }
  .make-mini { padding:0 9px; font-size:11.5px; opacity:0; }
  .card:hover .make-mini { opacity:1; }
  .fav-btn:hover, .make-mini:hover { background:var(--accent); color:#fff; }
  .fav-btn.on { background:#d4822a; color:#fff; }
  .body { padding:12px 14px 15px; }
  .name-row { display:flex; justify-content:space-between; align-items:baseline; gap:8px; }
  .name { font-family:"Songti SC","SimSun",Georgia,serif; font-size:17.5px; margin:0 0 2px; }
  .med-tag { font-size:11px; color:var(--sub); background:var(--chip); padding:1px 7px; border-radius:999px; white-space:nowrap; }
  .en { color:var(--sub); font-size:11px; letter-spacing:.6px; text-transform:uppercase; margin:0 0 8px; }
  .row { font-size:12.8px; margin:4px 0; }
  .row b { color:var(--accent); font-weight:600; margin-right:6px; }
  .chips { margin-top:8px; display:flex; flex-wrap:wrap; gap:5px; }
  .chip { background:var(--chip); color:var(--sub); font-size:11.5px; padding:2px 8px; border-radius:999px; }
  .hidden { display:none !important; }
  .empty { display:none; margin:40px 0; padding:34px; text-align:center; color:var(--sub); background:var(--card);
           border:1px dashed var(--line); border-radius:10px; }
  footer { margin-top:48px; color:var(--sub); font-size:13.5px; border-top:1px solid var(--line); padding-top:18px; }

  #lb { position:fixed; inset:0; background:rgba(16,14,12,.93); display:none; align-items:center; justify-content:center;
        z-index:99; padding:24px; }
  #lb.on { display:flex; }
  #lb .inner { display:flex; gap:26px; max-width:1220px; max-height:92vh; align-items:center; }
  #lb img { max-height:86vh; max-width:60vw; border-radius:8px; box-shadow:0 20px 60px rgba(0,0,0,.55); }
  #lb .info { color:#f3ece2; min-width:250px; max-width:340px; }
  #lb .info .badge { display:inline-block; background:rgba(224,165,122,.2); color:#e7b892; font-size:12px; padding:2px 10px; border-radius:999px; margin-bottom:8px; }
  #lb .info h3 { font-family:"Songti SC","SimSun",Georgia,serif; font-size:22px; margin:0 0 4px; }
  #lb .info p { font-size:13.5px; margin:7px 0; color:#d9cfc2; }
  #lb .info b { color:#e0a57a; margin-right:6px; }
  #lb .lb-make {
    display:inline-flex; align-items:center; justify-content:center; gap:6px; width:100%; margin-top:14px;
    padding:10px 16px; border-radius:999px; background:#c97b4b; color:#fff; font-weight:600; font-size:14px;
    text-decoration:none; border:none; cursor:pointer; transition:all .16s;
  }
  #lb .lb-make:hover { background:#de8f5c; transform:translateY(-1px); }
  #lb .lb-acts { margin-top:10px; display:flex; flex-wrap:wrap; gap:8px; }
  #lb .lb-acts a, #lb .lb-acts button {
    display:inline-flex; align-items:center; gap:5px; padding:7px 13px; border-radius:999px;
    font-size:12.5px; text-decoration:none; cursor:pointer; font-family:inherit;
    border:1px solid rgba(224,165,122,.45); background:rgba(255,255,255,.06); color:#f3ece2;
  }
  #lb .lb-acts a:hover, #lb .lb-acts button:hover { background:#9a5b3c; border-color:#9a5b3c; }
  #lb .lb-acts button.on { background:#d4822a; border-color:#d4822a; color:#fff; }
  #lb .close { position:absolute; top:18px; right:24px; color:#f3ece2; font-size:32px; cursor:pointer; line-height:1; }
  #lb .arrow { position:absolute; top:50%; transform:translateY(-50%); color:#f3ece2; font-size:40px; cursor:pointer;
               padding:12px 18px; user-select:none; }
  #lb .prev { left:14px; } #lb .next { right:14px; }
  #top { position:fixed; right:22px; bottom:22px; width:44px; height:44px; border-radius:50%; background:var(--accent);
         color:#fff; border:none; cursor:pointer; font-size:18px; box-shadow:0 6px 18px var(--shadow); display:none; z-index:40; }
  .toast {
    position:fixed; left:50%; bottom:28px; transform:translateX(-50%); background:rgba(24,20,17,.92);
    color:#fff; padding:9px 18px; border-radius:999px; font-size:13.5px; z-index:120;
    opacity:0; pointer-events:none; transition:opacity .2s;
  }
  .toast.on { opacity:1; }
  @media (max-width:1100px){ .packs-list { grid-template-columns:repeat(3, minmax(0, 1fr)); } }
  @media (max-width:900px){ #lb .inner { flex-direction:column; } #lb img { max-width:92vw; max-height:54vh; } .toolbar { position:static; margin:16px 0 0; } }
  @media (max-width:640px){
    .card.wide { grid-column:span 1; }
    body { padding:18px 12px 92px; }
    h1 { font-size:25px; }
    .cta a, .cta button { padding:8px 12px; font-size:12.5px; }
    .packs-list { display:flex; overflow-x:auto; gap:8px; padding-bottom:4px; scroll-snap-type:x proximity; }
    .pack-card { flex:0 0 162px; scroll-snap-align:start; }
    .search-wrap input { width:100%; }
    .make-mini { opacity:1; }
    .batch-bar { border-radius:18px; padding:10px 12px; gap:7px; }
    #lb .arrow { display:none; }
  }
</style>
<script>
try {
  if(localStorage.getItem('suibi_theme')==='dark') document.documentElement.setAttribute('data-theme','dark');
} catch {}
</script>
</head>
<body>
<div class="wrap">
  <header>
    <div class="hero">
      <div>
        <h1>全类型视觉素材总集</h1>
        <p class="lead">共 __COUNT__ 张 · __SECCOUNT__ 个细分分区 · 7 大门类 · 7 色系 · 5 质感。点击任意图片均可一键制作可翻开、带动态粒子的专属互动贺卡。</p>
      </div>
      <div class="cta">
        <a class="main" href="card.html">✨ 互动贺卡工坊</a>
        <a href="album.html">🖼 多图排布画册</a>
        <button type="button" id="btnRandom">🎲 随机抽一张</button>
        <button type="button" id="btnFavToggle">★ 收藏 (<span id="favCount">0</span>)</button>
        <button type="button" id="btnRecords">📦 我的记录</button>
      </div>
    </div>
    <p class="note">提示：支持 <strong>门类 + 色系 + 质感 + 场合 + 关键词</strong> 多维筛选；开启「☑ 批量选图」可连点多张一键排画册（灯箱支持手机左右滑动、键盘 ← → 翻页、R 随机、F 收藏）。</p>

    <div class="packs-box">
      <div class="packs-head">
        <b>🎨 场景一键出画册（精选 6 图配好版式与氛围，3 秒可发）</b>
        <span>点击直接进入多图工坊</span>
      </div>
      <div class="packs-list">
        <a class="pack-card" href="album.html?preset=birthday&ids=517,518,519,520,01,172"><img src="assets/thumbs/517.webp" loading="lazy" alt=""><div class="pack-info"><b>🎂 生日仪式</b><span>6图 · 宝丽来拍立得</span></div></a>
        <a class="pack-card" href="album.html?preset=healing&ids=02,06,462,793,794,795"><img src="assets/thumbs/02.webp" loading="lazy" alt=""><div class="pack-info"><b>🌸 治愈手账</b><span>6图 · 暖纸樱瓣</span></div></a>
        <a class="pack-card" href="album.html?preset=guochao&ids=745,746,747,749,738,805"><img src="assets/thumbs/745.webp" loading="lazy" alt=""><div class="pack-info"><b>🏮 国风新岁</b><span>6图 · 黑金杂志拼版</span></div></a>
        <a class="pack-card" href="album.html?preset=anime&ids=721,722,723,724,725,726"><img src="assets/thumbs/721.webp" loading="lazy" alt=""><div class="pack-info"><b>🌌 动漫星海</b><span>6图 · 电影胶片长卷</span></div></a>
        <a class="pack-card" href="album.html?preset=museum&ids=18,73,445,448,449,450"><img src="assets/thumbs/18.webp" loading="lazy" alt=""><div class="pack-info"><b>🏛 东方雅韵</b><span>6图 · 错落瀑布流</span></div></a>
        <a class="pack-card" href="album.html?preset=travel&ids=733,734,735,736,737,738"><img src="assets/thumbs/733.webp" loading="lazy" alt=""><div class="pack-info"><b>🌍 环游地标</b><span>6图 · 暗夜明信片</span></div></a>
      </div>
    </div>

    <div class="toolbar">
      <div class="row-bar">
        <div class="groups" id="groups">
          <button class="on" data-grp="all">全部类型<i>__COUNT__</i></button>
          __GRPBTN__
        </div>
        <div class="view-ctrls">
          <button type="button" class="pill-btn" id="btnBatchToggle" title="开启后点击图片即可连续多选进画册">☑ 批量选图</button>
          <button type="button" class="pill-btn" id="btnWallToggle" title="切换详情卡片 / 纯图画廊墙">🖼 纯图画廊墙</button>
          <button type="button" class="pill-btn" id="btnThemeToggle" title="切换暖纸画册 / 深色展馆">🌙 深色展馆</button>
        </div>
      </div>

      <div class="row-bar">
        <div class="color-row" id="colorFilters">
          <span class="bar-label">色系</span>
          <button type="button" class="clr-dot on" data-clr="all"><span class="sw rainbow"></span>全部</button>
          __CLRBTN__
        </div>
        <div class="filters" id="medFilters">
          <span class="bar-label">质感</span>
          <button type="button" class="on" data-med="all">全部</button>
          __MEDBTN__
        </div>
      </div>

      <div class="row-bar">
        <div class="filters" id="filters">
          <button type="button" class="on" data-kind="all">全部形态</button>
          <button type="button" data-kind="cover">仅封面<i>__COVER__</i></button>
          <span class="sep"></span>
          <button type="button" class="on" data-f="all">全部场合</button>
          __OCCBTN__
        </div>
        <div class="search-wrap">
          <input id="q" type="search" placeholder="搜索编号、风格、画面、动态…">
          <span class="hit">显示 <b id="hitCount">__COUNT__</b> / __COUNT__ 张</span>
          <button type="button" class="reset-btn" id="btnReset">重置筛选</button>
        </div>
      </div>
    </div>

    <div class="fav-bar" id="favBar">
      <span id="favSummary">已收藏 0 张素材</span>
      <div class="acts">
        <button type="button" class="primary" id="btnFavToAlbum">🖼 用已选的做多图画册</button>
        <button type="button" id="btnCopyFav">复制已选编号</button>
        <button type="button" id="btnClearFav">清空收藏</button>
      </div>
    </div>

    <div class="nav-box">
      <div class="nav-head">
        <span id="navHint">快速跳转分区（共 __SECCOUNT__ 个）</span>
        <button type="button" id="btnNavToggle">展开全部分区</button>
      </div>
      <nav class="nav collapsed" id="nav"></nav>
    </div>
  </header>

  <div class="empty" id="empty">没有匹配的素材，点「重置筛选」或换个组合条件试试。</div>
  __SECTIONS__
  <footer>
    选图即用：点击任意图片右上角或灯箱内「✨ 做贺卡」，即可用这 839 张素材中的任意一张制作可翻开动态贺卡并分享给朋友。
    <span style="margin-left:10px;opacity:.85">· MIT 开源项目：<a href="https://github.com/mo-candy/suibi-gift-cards" target="_blank" rel="noopener" style="color:var(--accent);text-decoration:none;font-weight:600">GitHub · mo-candy/suibi-gift-cards ↗</a></span>
  </footer>
</div>

<button id="top" title="回到顶部">↑</button>
<div class="batch-bar" id="batchBar">
  <span id="batchCount">已选 0 / 16 张（点任意图即选）</span>
  <button type="button" class="primary" id="btnBatchGo">🖼 排成多图画册</button>
  <button type="button" id="btnBatchFav">★ 加入收藏</button>
  <button type="button" id="btnBatchClear">清空</button>
  <button type="button" id="btnBatchExit">退出</button>
</div>
<div class="toast" id="toast"></div>
<div id="lb">
  <span class="close" id="lbClose">×</span>
  <span class="arrow prev" id="lbPrev">‹</span>
  <span class="arrow next" id="lbNext">›</span>
  <div class="inner">
    <img id="lbImg" src="" alt="">
    <div class="info">
      <span class="badge" id="lbSec"></span>
      <h3 id="lbName"></h3>
      <p id="lbEn" style="text-transform:uppercase;letter-spacing:.6px;font-size:12px"></p>
      <p><b>画面</b><span id="lbPic"></span></p>
      <p><b>动态</b><span id="lbFx"></span></p>
      <p><b>场合</b><span id="lbOcc"></span></p>
      <a class="lb-make" id="lbMake" href="card.html">✨ 用这张做互动贺卡</a>
      <div class="lb-acts">
        <a id="lbDownload" href="#" download>⬇ 下载大图</a>
        <a id="lbOpen" href="#" target="_blank" rel="noopener">原图 ↗</a>
        <button type="button" id="lbFav">☆ 收藏</button>
        <button type="button" id="lbRand">🎲 随机</button>
      </div>
    </div>
  </div>
</div>

<script>
const ITEMS = __ITEMS__;
const SECS = __SECS__;
const MED_LABEL = __MED_LABEL__;
const SEC_MAP = Object.fromEntries(SECS.map(s=>[s.id, s]));
const ITEM_MAP = Object.fromEntries(ITEMS.map(it=>[it.no, it]));

const FAV_KEY = 'suibi_gallery_favs_v1';
let favs = new Set();
try { favs = new Set(JSON.parse(localStorage.getItem(FAV_KEY) || '[]')); } catch {}
function saveFavs(){ try { localStorage.setItem(FAV_KEY, JSON.stringify([...favs])); } catch {} }

function toast(msg){
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('on');
  clearTimeout(toast._t);
  toast._t = setTimeout(()=>el.classList.remove('on'), 1800);
}

function cardHTML(it){
  const chips = it.occ.map(o=>`<span class="chip">${o}</span>`).join('');
  const secTitle = (SEC_MAP[it.sec] && SEC_MAP[it.sec].title) || '';
  const key = (it.name+' '+it.en+' '+it.pic+' '+it.fx+' '+it.no+' '+secTitle).toLowerCase();
  const isFav = favs.has(it.no);
  const mTag = MED_LABEL[it.med] || '';
  return `<article class="card${it.wide?' wide':''}" data-no="${it.no}" data-grp="${it.grp}" data-clr="${it.clr}" data-med="${it.med}" data-occ="${it.occ.join(',')}" data-key="${key.replace(/"/g,'&quot;')}">
    <div class="thumb" style="aspect-ratio:${it.ar}" data-no="${it.no}">
      <img loading="lazy" decoding="async" src="${it.thumb}" alt="${it.name}">
      <span class="no"><i class="dot" style="background:${it.hex}"></i>${it.no}</span>
      <span class="batch-badge" data-bb="${it.no}"></span>
      <div class="thumb-acts">
        <a class="make-mini" href="card.html?no=${encodeURIComponent(it.no)}" title="用这张做互动贺卡">✨ 做贺卡</a>
        <button type="button" class="fav-btn${isFav?' on':''}" data-fav="${it.no}" title="收藏 / 取消收藏">${isFav?'★':'☆'}</button>
      </div>
      <div class="wall-cap">
        <span>${it.name}</span>
        <a href="card.html?no=${encodeURIComponent(it.no)}">做贺卡</a>
      </div>
    </div>
    <div class="body">
      <div class="name-row">
        <h3 class="name">${it.name}</h3>
        <span class="med-tag">${mTag}</span>
      </div>
      <p class="en">${it.en}</p>
      <p class="row"><b>画面</b>${it.pic}</p>
      <p class="row"><b>动态</b>${it.fx}</p>
      <div class="chips">${chips}</div>
    </div>
  </article>`;
}

SECS.forEach(s=>{
  const el = document.getElementById(s.id);
  const list = ITEMS.filter(i=>i.sec===s.id);
  if(el){
    el.querySelector('.grid').innerHTML = list.map(cardHTML).join('');
    const cntEl = el.querySelector('.sec-cnt');
    if(cntEl) cntEl.textContent = list.length + ' 张';
  }
});

let grp = 'all', clr = 'all', med = 'all', kind = 'all', occ = 'all', q = '', onlyFav = false;
let navExpanded = false;

// 主题与纯图墙视图持久化
const btnWall = document.getElementById('btnWallToggle');
const btnTheme = document.getElementById('btnThemeToggle');
function syncModes(){
  const dark = document.documentElement.getAttribute('data-theme') === 'dark';
  btnTheme.textContent = dark ? '☀ 暖纸画册' : '🌙 深色展馆';
  btnTheme.classList.toggle('on', dark);
  const wall = document.body.classList.contains('wall-mode');
  btnWall.textContent = wall ? '📋 详情卡片' : '🖼 纯图画廊墙';
  btnWall.classList.toggle('on', wall);
}
try {
  if(localStorage.getItem('suibi_wall')==='1') document.body.classList.add('wall-mode');
} catch {}
syncModes();

btnWall.onclick = ()=>{
  document.body.classList.toggle('wall-mode');
  try { localStorage.setItem('suibi_wall', document.body.classList.contains('wall-mode') ? '1' : '0'); } catch {}
  syncModes();
};
btnTheme.onclick = ()=>{
  const next = document.documentElement.getAttribute('data-theme')==='dark' ? '' : 'dark';
  if(next) document.documentElement.setAttribute('data-theme', 'dark');
  else document.documentElement.removeAttribute('data-theme');
  try { localStorage.setItem('suibi_theme', next || 'light'); } catch {}
  syncModes();
};

function renderNav(){
  const list = grp==='all' ? SECS : SECS.filter(s=>s.grp===grp);
  document.getElementById('nav').innerHTML = list.map(s=>`<a href="#${s.id}">${s.title}<i>${s.count}</i></a>`).join('');
  document.getElementById('navHint').textContent = (grp==='all' ? '全部细分分区' : '当前门类分区') + '（' + list.length + ' 个）';
  const navEl = document.getElementById('nav');
  const toggleBtn = document.getElementById('btnNavToggle');
  if(list.length <= 16){
    navEl.classList.remove('collapsed');
    toggleBtn.style.display = 'none';
  } else {
    toggleBtn.style.display = '';
    navEl.classList.toggle('collapsed', !navExpanded);
    toggleBtn.textContent = navExpanded ? '收起分区目录' : '展开全部 ' + list.length + ' 个分区';
  }
}

function updateFavUI(){
  document.getElementById('favCount').textContent = favs.size;
  document.getElementById('btnFavToggle').classList.toggle('on', onlyFav);
  document.getElementById('favBar').classList.toggle('show', onlyFav || favs.size > 0);
  const ids = [...favs].sort((a,b)=>Number(a)-Number(b));
  document.getElementById('favSummary').textContent = favs.size
    ? ('已收藏 ' + favs.size + ' 张：' + ids.slice(0, 12).join(', ') + (ids.length > 12 ? ' …' : ''))
    : '还没有收藏素材，点击卡片右上角 ☆ 即可加入';
}

function apply(){
  let total = 0;
  document.querySelectorAll('.card').forEach(c=>{
    const o = c.dataset.occ ? c.dataset.occ.split(',') : [];
    const okGrp = grp==='all' || c.dataset.grp===grp;
    const okClr = clr==='all' || c.dataset.clr===clr;
    const okMed = med==='all' || c.dataset.med===med;
    const okKind = kind==='all' || c.closest('section').dataset.kind===kind;
    const okOcc = occ==='all' || o.includes(occ);
    const okQ = !q || c.dataset.key.includes(q);
    const okFav = !onlyFav || favs.has(c.dataset.no);
    const show = okGrp && okClr && okMed && okKind && okOcc && okQ && okFav;
    c.classList.toggle('hidden', !show);
    if(show) total++;
  });
  document.querySelectorAll('section[data-sec]').forEach(s=>{
    const vis = s.querySelectorAll('.card:not(.hidden)').length;
    s.classList.toggle('hidden', vis===0);
    const cntEl = s.querySelector('.sec-cnt');
    if(cntEl) cntEl.textContent = vis + ' 张';
  });
  document.getElementById('hitCount').textContent = total;
  document.getElementById('empty').style.display = total===0 ? 'block' : 'none';
  const dirty = grp!=='all' || clr!=='all' || med!=='all' || kind!=='all' || occ!=='all' || q!=='' || onlyFav;
  document.getElementById('btnReset').classList.toggle('show', dirty);
  renderNav();
  updateFavUI();
}

document.getElementById('groups').addEventListener('click', e=>{
  const b = e.target.closest('button'); if(!b) return;
  grp = b.dataset.grp;
  document.querySelectorAll('#groups button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');
  apply();
});

document.getElementById('colorFilters').addEventListener('click', e=>{
  const b = e.target.closest('button'); if(!b) return;
  clr = b.dataset.clr;
  document.querySelectorAll('#colorFilters button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');
  apply();
});

document.getElementById('medFilters').addEventListener('click', e=>{
  const b = e.target.closest('button'); if(!b) return;
  med = b.dataset.med;
  document.querySelectorAll('#medFilters button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');
  apply();
});

document.getElementById('filters').addEventListener('click', e=>{
  const b = e.target.closest('button'); if(!b) return;
  if(b.dataset.kind){
    kind = b.dataset.kind;
    document.querySelectorAll('#filters button[data-kind]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');
  } else if(b.dataset.f){
    occ = b.dataset.f;
    document.querySelectorAll('#filters button[data-f]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');
  }
  apply();
});

let qTimer = 0;
document.getElementById('q').addEventListener('input', e=>{
  clearTimeout(qTimer);
  qTimer = setTimeout(()=>{ q = e.target.value.trim().toLowerCase(); apply(); }, 120);
});

document.getElementById('btnReset').onclick = ()=>{
  grp='all'; clr='all'; med='all'; kind='all'; occ='all'; q=''; onlyFav=false;
  document.getElementById('q').value = '';
  document.querySelectorAll('#groups button').forEach(x=>x.classList.toggle('on', x.dataset.grp==='all'));
  document.querySelectorAll('#colorFilters button').forEach(x=>x.classList.toggle('on', x.dataset.clr==='all'));
  document.querySelectorAll('#medFilters button').forEach(x=>x.classList.toggle('on', x.dataset.med==='all'));
  document.querySelectorAll('#filters button[data-kind]').forEach(x=>x.classList.toggle('on', x.dataset.kind==='all'));
  document.querySelectorAll('#filters button[data-f]').forEach(x=>x.classList.toggle('on', x.dataset.f==='all'));
  apply();
};

document.getElementById('btnNavToggle').onclick = ()=>{ navExpanded = !navExpanded; renderNav(); };
document.getElementById('btnFavToggle').onclick = ()=>{ onlyFav = !onlyFav; apply(); };

document.getElementById('btnFavToAlbum').onclick = ()=>{
  if(!favs.size){ toast('请先点击图片右上角 ☆ 收藏几张图'); return; }
  const ids = [...favs].sort((a,b)=>Number(a)-Number(b)).slice(0, 16).join(',');
  location.href = 'album.html?ids=' + encodeURIComponent(ids);
};
document.getElementById('btnCopyFav').onclick = async ()=>{
  if(!favs.size){ toast('还没有收藏任何编号'); return; }
  const text = [...favs].sort((a,b)=>Number(a)-Number(b)).join(', ');
  try { await navigator.clipboard.writeText(text); toast('已复制 ' + favs.size + ' 个编号'); }
  catch { prompt('请复制已收藏编号：', text); }
};
document.getElementById('btnClearFav').onclick = ()=>{
  favs.clear(); saveFavs();
  document.querySelectorAll('.fav-btn.on').forEach(b=>{ b.classList.remove('on'); b.textContent='☆'; });
  if(onlyFav) onlyFav = false;
  apply();
  toast('已清空收藏');
};

function toggleFav(no){
  const on = !favs.has(no);
  if(on) favs.add(no); else favs.delete(no);
  saveFavs();
  const btn = document.querySelector(`.fav-btn[data-fav="${CSS.escape(no)}"]`);
  if(btn){ btn.classList.toggle('on', on); btn.textContent = on ? '★' : '☆'; }
  if(onlyFav && !on) apply();
  else updateFavUI();
  syncLbFav();
}

// 灯箱与随机抽图
const lb = document.getElementById('lb');
let cur = 0, curNo = '';
function visible(){ return [...document.querySelectorAll('.card:not(.hidden) .thumb')]; }
function syncLbFav(){
  const b = document.getElementById('lbFav');
  const on = favs.has(curNo);
  b.classList.toggle('on', on);
  b.textContent = on ? '★ 已收藏' : '☆ 收藏';
}
function show(i){
  const list = visible(); if(!list.length) return;
  cur = (i + list.length) % list.length;
  const a = list[cur];
  const it = ITEM_MAP[a.dataset.no];
  curNo = it.no;
  const secObj = SEC_MAP[it.sec];
  document.getElementById('lbImg').src = it.src;
  document.getElementById('lbSec').textContent = (secObj ? secObj.title : '') + ' · ' + (MED_LABEL[it.med] || '');
  document.getElementById('lbName').textContent = it.no + ' · ' + it.name;
  document.getElementById('lbEn').textContent = it.en;
  document.getElementById('lbPic').textContent = it.pic;
  document.getElementById('lbFx').textContent = it.fx;
  document.getElementById('lbOcc').textContent = it.occ.join(' / ');
  document.getElementById('lbMake').href = 'card.html?no=' + encodeURIComponent(it.no);
  document.getElementById('lbOpen').href = it.src;
  const dl = document.getElementById('lbDownload');
  dl.href = it.src;
  dl.download = it.no + '-' + it.name + '.webp';
  syncLbFav();
  lb.classList.add('on');
}
function showRandom(){
  const list = visible();
  if(!list.length){ toast('当前筛选下没有图片'); return; }
  show(Math.floor(Math.random() * list.length));
}

document.getElementById('btnRandom').onclick = showRandom;
document.getElementById('lbRand').onclick = showRandom;
document.getElementById('lbFav').onclick = ()=>{ if(curNo) toggleFav(curNo); };
if(window.SuibiKit){
  document.getElementById('btnRecords').onclick = ()=>window.SuibiKit.Vault.openDrawer(toast);
  window.SuibiKit.registerPWA();
}

// 批量选图进画册模式
let batchMode = false;
let batchList = [];
const btnBatch = document.getElementById('btnBatchToggle');
const batchBar = document.getElementById('batchBar');

function syncBatchUI(){
  document.body.classList.toggle('batch-mode', batchMode);
  btnBatch.classList.toggle('on', batchMode);
  btnBatch.textContent = batchMode ? `☑ 选图中 (${batchList.length})` : '☑ 批量选图';
  batchBar.classList.toggle('on', batchMode);
  document.getElementById('batchCount').textContent = `已选 ${batchList.length} / 16 张（点任意图即选）`;
  document.querySelectorAll('.card.batch-picked').forEach(c => {
    c.classList.remove('batch-picked');
    const b = c.querySelector('.batch-badge');
    if(b) b.textContent = '';
  });
  batchList.forEach((no, idx) => {
    const c = document.querySelector(`.card[data-no="${CSS.escape(no)}"]`);
    if(c){
      c.classList.add('batch-picked');
      const b = c.querySelector('.batch-badge');
      if(b) b.textContent = String(idx + 1);
    }
  });
}

function toggleBatchPick(no){
  const i = batchList.indexOf(no);
  if(i >= 0) batchList.splice(i, 1);
  else {
    if(batchList.length >= 16){ toast('单本画册最多选 16 张'); return; }
    batchList.push(no);
  }
  syncBatchUI();
}

btnBatch.onclick = ()=>{ batchMode = !batchMode; syncBatchUI(); if(batchMode) toast('已开启批量选图，直接点击图片勾选顺序'); };
document.getElementById('btnBatchExit').onclick = ()=>{ batchMode = false; syncBatchUI(); };
document.getElementById('btnBatchClear').onclick = ()=>{ batchList = []; syncBatchUI(); };
document.getElementById('btnBatchFav').onclick = ()=>{
  if(!batchList.length){ toast('先点选几张图吧'); return; }
  batchList.forEach(no => favs.add(no));
  saveFavs();
  batchList.forEach(no => {
    const b = document.querySelector(`.fav-btn[data-fav="${CSS.escape(no)}"]`);
    if(b){ b.classList.add('on'); b.textContent = '★'; }
  });
  updateFavUI();
  toast('已将 ' + batchList.length + ' 张加入收藏');
};
document.getElementById('btnBatchGo').onclick = ()=>{
  if(!batchList.length){ toast('先点选至少 1 张图片'); return; }
  location.href = 'album.html?ids=' + encodeURIComponent(batchList.join(','));
};

document.addEventListener('click', e=>{
  if(e.target.closest('.make-mini') || e.target.closest('.wall-cap a')) return;
  const fb = e.target.closest('.fav-btn');
  if(fb){ e.stopPropagation(); toggleFav(fb.dataset.fav); return; }
  const t = e.target.closest('.thumb');
  if(t){
    e.preventDefault();
    if(batchMode){ toggleBatchPick(t.dataset.no); return; }
    const list = visible(); show(list.indexOf(t)); return;
  }
  if(e.target===lb) lb.classList.remove('on');
});

// 首页灯箱触控左右滑动切图
let lbTx0 = 0, lbTy0 = 0, lbTdx = 0, lbTdy = 0, lbTouching = false;
lb.addEventListener('touchstart', e => {
  if(e.touches.length !== 1) return;
  lbTx0 = e.touches[0].clientX; lbTy0 = e.touches[0].clientY;
  lbTdx = 0; lbTdy = 0; lbTouching = true;
}, { passive: true });
lb.addEventListener('touchmove', e => {
  if(!lbTouching || e.touches.length !== 1) return;
  lbTdx = e.touches[0].clientX - lbTx0;
  lbTdy = e.touches[0].clientY - lbTy0;
}, { passive: true });
lb.addEventListener('touchend', () => {
  if(!lbTouching) return;
  lbTouching = false;
  if(Math.abs(lbTdx) > Math.abs(lbTdy) && Math.abs(lbTdx) >= 45){
    show(lbTdx < 0 ? cur + 1 : cur - 1);
  } else if(lbTdy > 90 && Math.abs(lbTdx) < 60){
    lb.classList.remove('on');
  }
});
document.getElementById('lbClose').onclick = ()=>lb.classList.remove('on');
document.getElementById('lbPrev').onclick = ()=>show(cur-1);
document.getElementById('lbNext').onclick = ()=>show(cur+1);
document.addEventListener('keydown', e=>{
  if(!lb.classList.contains('on')) return;
  if(e.key==='Escape') lb.classList.remove('on');
  if(e.key==='ArrowLeft') show(cur-1);
  if(e.key==='ArrowRight') show(cur+1);
  if(e.key==='r' || e.key==='R') showRandom();
  if((e.key==='f' || e.key==='F') && curNo) toggleFav(curNo);
});

const topBtn = document.getElementById('top');
addEventListener('scroll', ()=>{ topBtn.style.display = scrollY>600 ? 'block' : 'none'; });
topBtn.onclick = ()=>scrollTo({top:0, behavior:'smooth'});

apply();
</script>
</body>
</html>
"""

occ_order = ['生日', '感谢', '表白', '新年', '圣诞', '纪念', '家人朋友', '通用', '旅行']
occ_count = {o: sum(1 for i in out_items if o in i['occ']) for o in occ_order}
occ_btn = '\n          '.join(
    '<button type="button" data-f="%s">%s<i>%d</i></button>' % (o, o, occ_count[o]) for o in occ_order if occ_count[o])

grp_btn = '\n          '.join(
    '<button type="button" data-grp="%s">%s<i>%d</i></button>' % (gid, gname, grp_counts[gid])
    for gid, gname, _ in GROUPS if grp_counts[gid])

clr_btn = '\n          '.join(
    '<button type="button" class="clr-dot" data-clr="%s"><span class="sw" style="background:%s"></span>%s<i>%d</i></button>'
    % (cid, hex_sw, cname, clr_counts[cid])
    for cid, cname, hex_sw in COLORS if clr_counts[cid])

med_btn = '\n          '.join(
    '<button type="button" data-med="%s">%s<i>%d</i></button>' % (mid, mname, med_counts[mid])
    for mid, mname in MEDIUMS if med_counts[mid])

sections_html = []
for s in sections:
    sections_html.append(
        '  <section data-sec id="%s" data-kind="%s" data-grp="%s">\n'
        '    <h2>%s <span class="sec-cnt"></span></h2>\n'
        '    <p class="sec-desc">%s</p>\n'
        '    <div class="grid"></div>\n'
        '  </section>' % (s['id'], s['kind'], s['grp'], s['title'], s['desc']))

cover_n = sum(1 for i in out_items if i['sec'] not in ('c6', 'c7'))
ref_n = len(out_items) - cover_n

secs_json = [{'id': s['id'], 'title': s['title'], 'grp': s['grp'], 'count': counts[s['id']]} for s in sections]
med_label_map = {mid: mname for mid, mname in MEDIUMS}

html = (HTML
        .replace('__COUNT__', str(len(out_items)))
        .replace('__SECCOUNT__', str(len(sections)))
        .replace('__COVER__', str(cover_n))
        .replace('__REF__', str(ref_n))
        .replace('__GRPBTN__', grp_btn)
        .replace('__CLRBTN__', clr_btn)
        .replace('__MEDBTN__', med_btn)
        .replace('__OCCBTN__', occ_btn)
        .replace('__SECTIONS__', '\n'.join(sections_html))
        .replace('__ITEMS__', json.dumps(out_items, ensure_ascii=False))
        .replace('__SECS__', json.dumps(secs_json, ensure_ascii=False))
        .replace('__MED_LABEL__', json.dumps(med_label_map, ensure_ascii=False)))

with open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8') as f:
    f.write(html)

print('items:', len(out_items), '| sections:', len(sections), '| missing:', len(missing))
print('colors:', clr_counts)
print('mediums:', med_counts)
total = 0
for root, _, files in os.walk(os.path.join(HERE, 'assets')):
    for fn in files:
        total += os.path.getsize(os.path.join(root, fn))
print('assets size: %.1f MB' % (total / 1048576))

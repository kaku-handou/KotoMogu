# パネル（panels.html）の外国語版を作る：中国語 zh・フランス語 fr・トルコ語 tr
# panels/src で： ..\..\python\.venv\Scripts\python.exe translate.py
#   → panels/KOTOHA_panels_A3_2127_zh.pdf・_fr.pdf・_tr.pdf
# フォントとアイコンをネットから読むので、ネットにつないで実行する。
# しくみ：panels.html を読み、下の表の日本語を訳に置きかえて、PDF にする。
#   panels.html の文を直したら、下の表の日本語と訳も直す。
#   直し忘れると「見つからない」「日本語が残っている」と出て止まる。
# 訳の書き方：文だけ、または（文, 文字の大きさ px）
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
LANGS = ["zh", "fr", "tr"]

TEAL = '<span style="color:var(--teal)">'
WARM = '<span style="color:var(--warm-d)">'
SKY = '<span style="color:#7FD3DD">'
MARK = '<span class="mark" style="color:var(--warm-d)">'
BIG1 = '<span style="color:var(--teal);font-size:1.5em;line-height:1">'
BIG2 = '<span style="color:#D9740F;font-size:1.35em;line-height:1">'
KW = '<span class="kw">'
E = '</span>'

# （日本語, 中国語, フランス語, トルコ語）
TABLE = [
    # ───── 1枚目　孤独 ─────
    (f'100年後、人はもっと{BIG1}孤独{E}になる？',
     f'100年后，人会更{BIG1}孤独{E}吗？',
     (f'Dans 100 ans, serons-nous plus {BIG1}seuls{E} ?', 43),
     (f'100 yıl sonra daha {BIG1}yalnız{E} mı olacağız?', 43)),
    ('はじめは、こう考えた', '最初，我们这样想', 'Au départ, nous pensions ceci', 'İlk başta şöyle düşündük'),
    ('<span>100年前</span>', '<span>100年前</span>', '<span>il y a 100 ans</span>', '<span>100 yıl önce</span>'),
    ('<span>今</span>', '<span>现在</span>', '<span>aujourd’hui</span>', '<span>bugün</span>'),
    ('<span>100年後（想像）</span>', '<span>100年后（想象）</span>', '<span>dans 100 ans ?</span>', '<span>100 yıl sonra?</span>'),
    ('家族や近所と、<br>いつもいっしょ', '和家人、邻居，<br>总在一起',
     'Famille et voisins,<br>toujours ensemble', 'Aile ve komşularla<br>hep bir arada'),
    ('スマホとネットで、<br>会わずに話せる', '靠手机和网络，<br>不见面也能聊',
     'Mobile et Internet :<br>parler sans se voir', 'Telefon ve internetle<br>buluşmadan konuşuruz'),
    ('AI や脳チップで、<br>会わなくてもすむ', '靠AI和脑芯片，<br>不用见面也行',
     ('IA, puces cérébrales :<br>plus besoin de se voir', 23), ('Yapay zekâ, beyin çipi:<br>buluşmaya gerek yok', 23)),
    ('最初の仮説</span>直接会わなくなるから、人はもっと孤独になる。',
     '最初的假设</span>因为不再直接见面，人会越来越孤独。',
     'Première hypothèse</span>Moins on se voit, plus on est seul.',
     'İlk varsayım</span><span style="font-size:28px">Yüz yüze görüşmedikçe daha çok yalnızlaşırız.</span>'),
    ('この仮説を、確かめてみた', '我们来验证这个假设', 'Et si on vérifiait ?', 'Bu varsayımı sınadık'),
    ('もし、仮説が正しいなら', '如果假设成立', 'Si l’hypothèse est vraie', 'Varsayım doğruysa'),
    ('でも、実際は', '但实际上', 'Mais en réalité', 'Ama gerçekte'),
    (f'{SKY}会っていれば{E}、<br>孤独じゃないはず', f'{SKY}只要见面{E}，<br>就不会孤独',
     f'{SKY}Si on se voit{E},<br>on n’est pas seul', f'{SKY}Görüşüyorsak{E}<br>yalnız değiliz'),
    ('同じ家に住んでいても、会話がなければ', '住在同一个家，却没有交流',
     'Même toit, mais sans se parler :', 'Aynı evde yaşasak da konuşmazsak'),
    ('>孤独。<', '>依然孤独。<', '>on est seul.<', '>yalnızız.<'),
    (f'{SKY}会わなければ{E}、<br>孤独なはず', f'{SKY}只要不见面{E}，<br>就会孤独',
     (f'{SKY}Si on ne se voit pas{E},<br>on est seul', 25), f'{SKY}Görüşmüyorsak{E}<br>yalnızız'),
    ('はなれて暮らしても、はげまし合えば', '即使分开生活，只要互相鼓励',
     'Loin, mais en s’encourageant :', 'Uzakta olsak da destek olursak'),
    ('>つながっている。<', '>心就连在一起。<', '>on reste liés.<', '>birbirimize bağlıyız.<'),
    ('だから、直接会わないことは、孤独の本質的な原因ではない。', '所以，不直接见面，并不是孤独的根本原因。',
     'Ne pas se voir n’est donc pas la cause profonde de la solitude.',
     'Yani yüz yüze görüşmemek, yalnızlığın asıl nedeni değil.'),
    (f'つながりの本質は、会うことだけでなく、{MARK}影響を与え合うこと{E}。',
     f'联系的本质，不只是见面，而是{MARK}互相影响{E}。',
     (f'Se lier, ce n’est pas que se voir : c’est {MARK}s’influencer l’un l’autre{E}.', 28),
     (f'Bağın özü yalnızca görüşmek değil, {MARK}birbirimizi etkilemektir{E}.', 30)),
    ('では、影響を与え合う機会は、なぜ減った？', '那么，互相影响的机会为什么变少了？',
     ('Pourquoi avons-nous moins d’occasions de nous influencer ?', 29),
     'Peki, birbirimizi etkileme fırsatı neden azaldı?'),
    ('<span>ひとりで生きられる</span>', '<span>一个人也能生活</span>', '<span>On peut vivre seul</span>',
     '<span style="font-size:28px">Tek başına yaşanabiliyor</span>'),
    (f'{KW}食べ物{E}・{KW}労働力{E}・{KW}情報{E}のために、人を必要とし、必要とされてきた。今は、ひとりでも暮らせる。',
     f'为了{KW}食物{E}、{KW}劳动力{E}、<br>{KW}信息{E}，人们曾互相需要。<br>如今，一个人也能生活。',
     (f'Pour {KW}manger{E}, {KW}travailler{E}, {KW}s’informer{E}, on avait besoin les uns des autres. Aujourd’hui, on peut vivre seul.', 22),
     (f'{KW}Yiyecek{E}, {KW}iş gücü{E} ve {KW}bilgi{E} için insanlar birbirine ihtiyaç duyardı. Bugün tek başına da yaşanabiliyor.', 22)),
    ('出典: 国勢調査', '出处：日本人口普查', 'Source : recensement du Japon', 'Kaynak: Japonya nüfus sayımı'),
    ('1つの家に暮らす人', '每户平均人数', 'Personnes par foyer', 'Hane başına kişi'),
    ('4.99人', '4.99人', '4,99', '4,99'),
    ('2.26人', '2.26人', '2,26', '2,26'),
    ('100年後、AI が仕事の多くを代わると、人は<br>社会からも必要とされにくくなるだろう。',
     '100年后，如果AI承担了大部分工作，<br>社会或许也不再那么需要人。',
     ('Dans 100 ans, si l’IA assure une grande partie du travail, la société aura sans doute moins besoin de nous.', 21),
     ('100 yıl sonra işlerin çoğunu yapay zekâ üstlenirse, toplum da insana daha az ihtiyaç duyabilir.', 21)),
    ('<span>同じ時間が減った</span>', '<span>共同的时间变少了</span>',
     '<span style="font-size:26px">Moins de temps partagé</span>', '<span>Ortak zaman azaldı</span>'),
    ('昔の食卓', '以前的餐桌', 'Hier, à table', 'Eski sofra'),
    ('今の食卓', '现在的餐桌', 'Aujourd’hui', 'Bugünkü sofra'),
    ('同じテレビ、<br>同じ話題', '同一台电视，<br>同样的话题', 'Même télé,<br>mêmes sujets', 'Aynı televizyon,<br>aynı konu'),
    ('会っているのに、<br>別々のスマホ', '明明在一起，<br>却各看手机', 'Ensemble, mais<br>chacun son écran', 'Bir arada ama<br>herkes telefonda'),
    ('つながりは、会話だけでなく、<br>同じ時間を過ごすことでも育つ。', '联系不只靠交谈，<br>也在共度的时间里加深。',
     ('Le lien grandit en se parlant, mais aussi en partageant du temps.', 21),
     ('Bağ yalnızca konuşarak değil, birlikte zaman geçirerek de güçlenir.', 21)),
    ('技術が進むほど、世の中は生きやすくなる。', '技术越进步，生活就越容易。',
     'Plus la technologie progresse, plus la vie devient facile.', 'Teknoloji ilerledikçe yaşamak kolaylaşıyor.'),
    (f'でも、生きやすくなるほど、{SKY}人は孤独になっていく。{E}', f'但生活越容易，{SKY}人却越来越孤独。{E}',
     (f'Mais plus la vie est facile, {SKY}plus on se retrouve seul.{E}', 30),
     f'Ama yaşamak kolaylaştıkça {SKY}yalnızlaşıyoruz.{E}'),

    # ───── 2枚目　コトハ ─────
    (f'{BIG2}コトハ{E}は人をつなぐ仲介者', (f'{BIG2}KOTOHA{E}是连接人与人的桥梁', 58),
     (f'{BIG2}KOTOHA{E}, trait d’union entre les gens', 45),
     (f'{BIG2}KOTOHA{E}, insanları birbirine bağlayan köprü', 40)),
    (f'{TEAL}原点は、{E}老人ホームの<br>ゴールデンレトリバー', f'{TEAL}原点是{E}养老院里的<br>金毛寻回犬',
     (f'{TEAL}Origine :{E} un golden retriever<br>en maison de retraite', 21),
     (f'{TEAL}İlham kaynağı:{E} huzurevindeki<br>golden retriever', 21)),
    ('まわりに人が集まり、話が生まれた。', '大家围在它身边，聊了起来。', 'On se réunissait, on parlait.',
     'İnsanlar toplanır, sohbet başlardı.'),
    ('人と人のあいだに', '在人与人之间', 'Entre les gens', 'İnsanların arasında'),
    ('>だから、コトハは<', '>所以，KOTOHA是<', '>C’est pourquoi KOTOHA est<', '>Bu yüzden KOTOHA,<'),
    (f'{WARM}時代を超えて{E}、人と人をつなぐ<br>きっかけをつくるペット', f'{WARM}跨越时代{E}，为人与人<br>创造联系契机的宠物',
     (f'un animal qui aide les gens<br>à tisser des liens,<br>{WARM}à travers les époques{E}', 25),
     (f'{WARM}çağları aşarak{E} insanların<br>bağ kurmasına vesile olan<br>bir evcil hayvan', 25)),
    ('コトハの 4つの設計', 'KOTOHA的4个设计', 'Les 4 principes de KOTOHA', 'KOTOHA’nın 4 tasarım ilkesi'),
    # ①
    ('みんなで育てる', '大家一起养', ('On l’élève ensemble', 31), 'Birlikte büyütürüz'),
    ('家族・友だち・町の人で、<br>同じ一匹を育てる。', '家人、朋友、街坊，<br>一起养同一只。',
     ('En famille, entre amis, entre voisins,<br>on élève un seul et même KOTOHA.', 22),
     ('Aile, arkadaşlar, komşular:<br>hepimiz aynı KOTOHA’yı büyütürüz.', 22)),
    ('<b>孤独の原因</b>同じ時間が減った', '<b>孤独的原因</b>共同的时间变少了',
     '<b>Cause de solitude</b>Moins de temps partagé', '<b>Yalnızlık nedeni</b>Ortak zaman azaldı'),
    ('同じ目的と、<br>同じ時間をつくる。', '创造共同的目标，<br>和共同的时间。',
     'Créer un but commun<br>et du temps commun.', 'Ortak bir amaç ve<br>ortak zaman yaratır.'),
    # ②
    ('手がかかる', '需要照顾', ('Il demande de l’attention', 26), 'İlgi ister'),
    ('おなかがすくし、さみしいと鳴く。<br>ひとりでは、育てきれない。', '会饿，寂寞了会叫。<br>一个人照顾不来。',
     ('Il a faim ; seul, il se met à appeler.<br>On ne peut pas l’élever seul.', 22),
     ('Acıkır, yalnız kalınca seslenir.<br>Tek başına büyütülemez.', 22)),
    ('<b>孤独の原因</b>ひとりで生きられる', '<b>孤独的原因</b>一个人也能生活',
     '<b>Cause de solitude</b>On peut vivre seul', '<b>Yalnızlık nedeni</b>Tek başına yaşanabiliyor'),
    ('<span style="letter-spacing:-.045em">コトハが人を求めるから、</span><br>人が人を求める。', '因为KOTOHA需要人，<br>人们也会需要彼此。',
     ('KOTOHA a besoin de nous, alors<br>nous avons besoin des autres.', 24),
     ('KOTOHA bizi aradığı için<br>biz de birbirimizi ararız.', 28)),
    # ③
    ('ことばで性格が育つ', '话语塑造性格', ('Un caractère né des mots', 26), 'Kişiliği sözle gelişir'),
    ('<span style="white-space:nowrap;letter-spacing:-.02em">あなたのことばで変わったコトハに、</span><br>ほかの人も会う。その逆も。',
     '因你的话而改变的KOTOHA，<br>别人也会遇见。反之亦然。',
     ('D’autres rencontrent le KOTOHA<br>changé par vos mots, et vice versa.', 22),
     ('Sözlerinizle değişen KOTOHA’yla<br>başkaları da tanışır; siz de onlarınkiyle.', 21)),
    ('<b>つながりの本質</b>影響を与え合うこと', '<b>联系的本质</b>互相影响',
     '<b>Essence du lien</b>Influence mutuelle', '<b>Bağın özü</b>Birbirimizi etkilemek'),
    ('はなれていても、<br>影響を与え合える。', '即使相隔遥远，<br>也能互相影响。',
     'Même loin, on peut<br>s’influencer.', 'Uzakta olsak da<br>birbirimizi etkileriz.'),
    # ④
    ('100年忘れない', '100年也不忘', '100 ans sans oublier', '100 yıl unutmaz'),
    ('もらったことばは羽になり、<br>つばさに残りつづける。', '收到的话语变成羽毛，<br>一直留在翅膀上。',
     ('Vos mots deviennent des plumes<br>qui restent sur son aile.', 22),
     ('Aldığı sözler tüye dönüşür,<br>kanadında hep kalır.', 22)),
    ('<b>コトハの役割</b>時代を超えて、つなぐ', '<b>KOTOHA的使命</b>跨越时代，连接人',
     '<b>Rôle de KOTOHA</b>Relier les époques', '<b>KOTOHA’nın rolü</b>Çağları bağlamak'),
    ('今日のことばが、<br>2127年のだれかに届く。', '今天的话，会传到<br>2127年的某个人那里。',
     ('Les mots d’aujourd’hui<br>atteindront quelqu’un en 2127.', 23.5),
     'Bugünün sözleri 2127’de<br>birine ulaşır.'),
    # つながっている
    (f'いつも、{WARM}コトハを通じて{E}つながっている', f'始终，{WARM}通过KOTOHA{E}连在一起',
     f'Toujours liés, {WARM}grâce à KOTOHA{E}', f'{WARM}KOTOHA sayesinde{E} hep bağlıyız'),
    ('上京した子どもと、実家の親', '在外打拼的孩子和老家父母', ('Parents et enfant parti loin', 21), 'Uzaktaki çocuk ve ailesi'),
    ('はなれて暮らす恋人どうし', '异地恋的两个人', 'Couples à distance', 'Uzaktaki sevgililer'),
    ('海外の人と、ことばをこえて', '和海外的人，跨越语言', 'Par-delà pays et langues', ('Diller ve ülkeler ötesinde', 22)),
    ('ひとり暮らしの人と、町の人', '独居的人和街坊邻居', ('Personnes seules et voisins', 21), ('Yalnız yaşayan ve mahalleli', 21)),
    ('さりげない見守りにも', '也是默默的守护', 'Une veille discrète', 'Hissettirmeden göz kulak olmak'),
    ('世話をしている＝今日も元気。<br>はなれた家族に、そっと伝わる。', '在照顾它＝今天也很好。<br>悄悄告诉远方的家人。',
     ('Il s’en occupe = il va bien aujourd’hui.<br>La famille, au loin, le sait.', 22),
     ('Ona bakıyorsa, bugün de iyi demektir.<br>Uzaktaki aile bunu bilir.', 22)),
    ('身近に話せる人がいなくても', '身边没有能聊的人也不怕', 'Même sans personne à qui parler', 'Yakında konuşacak kimse yoksa'),
    ('友だちが少なくなっても、コトハが人と人を結びつける。', '即使朋友变少，<br>KOTOHA也会连接人与人。',
     ('Même avec moins d’amis,<br>KOTOHA rapproche les gens.', 22),
     ('Arkadaşlar azalsa da KOTOHA<br>insanları birbirine bağlar.', 22)),
    ('あなたなら、だれとコトハを育てたい？', '你想和谁一起养KOTOHA？',
     ('Et vous, avec qui élèveriez-vous KOTOHA ?', 37), ('Siz KOTOHA’yı kiminle büyütmek isterdiniz?', 36)),
    ('alt="コトハ"', 'alt="KOTOHA"', 'alt="KOTOHA"', 'alt="KOTOHA"'),
]

# 言語ごとの見た目
FONT_ZH = "https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;800&family=Oxanium:wght@500;700&display=block"
LATIN = """
.era .hd span:last-child{font-size:21px}
.body{line-height:1.4}
.body .kw{font-size:1.1em}
.design .pic{width:206px} .design .pic svg{width:190px}
.design .txt{min-width:0} .design .eff{width:394px} .design .why{font-size:18px}
.design .t{font-size:32px;margin-bottom:4px}
.design .ans{font-size:28px;letter-spacing:-.015em}
.why-card{padding-top:14px} .why-card [style*="top:-26px"]{font-size:14px!important;top:-21px!important}
.why-card .point{line-height:1.34;text-wrap:pretty}
.why-card [style*="height:200px"]{height:180px!important} .why-card svg[height="156"]{height:136px} .why-card svg[height="96"]{height:76px}
.hubi{font-size:22px}
"""
CSS = {
    "zh": ".kw{white-space:nowrap} section,svg text{font-family:'Noto Sans SC',sans-serif!important} svg text[font-family],svg g[font-family] text{font-family:'Oxanium'!important}",
    "fr": LATIN,
    "tr": LATIN,
}
TITLE = {"zh": "KOTOHA 展板（孤独・KOTOHA）", "fr": "KOTOHA – panneaux", "tr": "KOTOHA – panolar"}


def sized(t):
    if isinstance(t, str):
        return t
    text, px = t
    return f'<span style="font-size:{px}px">{text}</span>'


def make(lang, src):
    s = src
    for n, row in enumerate(TABLE):               # いったん番号に変える（訳した文を、もう一度さわらないため）
        if row[0] not in s:
            sys.exit(f"panels.html に見つからない：{row[0]}")
        s = s.replace(row[0], f"\0{n}\0")
    k = 1 + LANGS.index(lang)
    s = re.sub("\0(\\d+)\0", lambda m: sized(TABLE[int(m[1])][k]), s)
    left = re.findall("[ぁ-んァ-ヶ][^<]*" if lang == "zh" else "[ぁ-んァ-ヶ一-龥][^<]*", s.split("</style>")[1])
    if left:
        sys.exit(f"{lang} に日本語が残っている：{left}")
    s = s.replace('lang="ja"', f'lang="{"zh-Hans" if lang == "zh" else lang}"')
    s = re.sub("<title>.*?</title>", f"<title>{TITLE[lang]}</title>", s)
    if lang == "zh":
        s = re.sub(r'https://fonts\.googleapis[^"]*', FONT_ZH, s)
        s = s.replace("img/k_toi.svg", "img/k_toi_zh.svg")
    return s.replace("</style>", CSS[lang] + "</style>", 1)


def main():
    src = open(os.path.join(HERE, "panels.html"), encoding="utf-8").read()
    head, body = src.split("</style>", 1)
    body = re.sub("<template.*?</template>", "", body, flags=re.S)
    src = head + "</style>" + re.sub("<!--.*?-->", "", body, flags=re.S)
    for lang in [a for a in sys.argv[1:] if a in LANGS] or LANGS:
        page = os.path.join(HERE, f"_panels_{lang}.html")   # 途中のファイル（img/ を読むため、ここに置く）
        pdf = os.path.join(OUT, f"KOTOHA_panels_A3_2127_{lang}.pdf")
        with open(page, "w", encoding="utf-8") as f:
            f.write(make(lang, src))
        if "--html" in sys.argv:                            # 見た目を調べるとき：途中のファイルだけ作る
            continue
        r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            "--virtual-time-budget=20000",
                            f"--user-data-dir={os.path.join(tempfile.gettempdir(), 'kotoha-print')}",
                            f"--print-to-pdf={pdf}", "file:///" + page.replace("\\", "/")],
                           capture_output=True, text=True, errors="replace")
        os.remove(page)
        print("できた：" if "written to file" in r.stderr + r.stdout else "★ 作れなかった（PDF を開いていたら閉じる）：", pdf)


if __name__ == "__main__":
    main()

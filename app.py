import sqlite3, hashlib, json, os, re, requests
from flask import Flask, request, jsonify, send_from_directory, g
from datetime import datetime, timedelta
import jwt

# ─── CONFIG ──────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder='static', template_folder='static')

@app.after_request
def add_cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET,POST,OPTIONS'
    return response

@app.route('/api/<path:path>', methods=['OPTIONS'])
def options_handler(path):
    from flask import Response
    return Response('', 200)


SECRET_KEY  = os.environ.get('SECRET_KEY', 'M10K_MENTORIA_SECRET_2024_xK9!mP')
# API key fica no servidor — usuário não precisa configurar nada
ANTHROPIC_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
DB_PATH = os.environ.get('DB_PATH', '/tmp/m10k.db')

# ─── DATABASE ────────────────────────────────────────────────────────────────
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db: db.close()

def init_db():
    with sqlite3.connect(DB_PATH) as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            nome      TEXT NOT NULL,
            email     TEXT UNIQUE NOT NULL,
            hash      TEXT NOT NULL,
            created   TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS roteiros (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id   INTEGER NOT NULL,
            payload   TEXT NOT NULL,
            resultado TEXT,
            created   TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        ''')

init_db()

# ─── HELPERS ─────────────────────────────────────────────────────────────────
def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def make_token(uid, email, nome):
    return jwt.encode(
        {'uid': uid, 'email': email, 'nome': nome,
         'exp': datetime.utcnow() + timedelta(days=30)},
        SECRET_KEY, algorithm='HS256'
    )

def get_token():
    h = request.headers.get('Authorization', '')
    if not h.startswith('Bearer '): return None
    try:    return jwt.decode(h[7:], SECRET_KEY, algorithms=['HS256'])
    except: return None

# ─── AUTH ─────────────────────────────────────────────────────────────────────
@app.route('/api/cadastro', methods=['POST'])
def cadastro():
    d = request.json or {}
    nome  = d.get('nome', '').strip()
    email = d.get('email', '').strip().lower()
    senha = d.get('senha', '')
    if not nome or not email or not senha:
        return jsonify({'erro': 'Preencha todos os campos'}), 400
    if len(senha) < 6:
        return jsonify({'erro': 'Senha mínimo 6 caracteres'}), 400
    if '@' not in email:
        return jsonify({'erro': 'E-mail inválido'}), 400
    db = get_db()
    if db.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone():
        return jsonify({'erro': 'E-mail já cadastrado'}), 409
    cur = db.execute('INSERT INTO users(nome,email,hash) VALUES(?,?,?)',
                     (nome, email, sha(senha)))
    db.commit()
    token = make_token(cur.lastrowid, email, nome)
    return jsonify({'token': token, 'nome': nome, 'email': email})

@app.route('/api/login', methods=['POST'])
def login():
    d = request.json or {}
    email = d.get('email', '').strip().lower()
    senha = d.get('senha', '')
    if not email or not senha:
        return jsonify({'erro': 'Preencha e-mail e senha'}), 400
    db = get_db()
    u = db.execute('SELECT * FROM users WHERE email=? AND hash=?',
                   (email, sha(senha))).fetchone()
    if not u:
        return jsonify({'erro': 'E-mail ou senha incorretos'}), 401
    return jsonify({'token': make_token(u['id'], u['email'], u['nome']),
                    'nome': u['nome'], 'email': u['email']})

# ─── GERAR ────────────────────────────────────────────────────────────────────
@app.route('/api/gerar', methods=['POST'])
def gerar():
    tok = get_token()
    if not tok: return jsonify({'erro': 'Não autorizado'}), 401

    d   = request.json or {}
    ana = d.get('ana', {})
    vol = d.get('vol', {})
    days = int(d.get('days', 7))
    tipo = d.get('tipo', 'todos')

    nome      = ana.get('nome', '').strip()
    trabalho  = ana.get('trabalho', '').strip()
    nicho     = ana.get('nicho', trabalho)
    publico   = ana.get('publico', f'seguidores interessados em {trabalho}')
    diferencial = ana.get('diferencial', 'expertise e resultados comprovados')
    tom       = ana.get('tom', 'inspirador')
    instagram = ana.get('instagram', '')
    objetivo  = ana.get('objetivo', [])

    stories_pd = int(vol.get('stories_por_dia', 3))
    reels_pd   = int(vol.get('reels_por_dia', 1))
    reels_int  = bool(vol.get('reels_intercalar', False))
    posts_pd   = int(vol.get('posts_por_dia', 1))
    posts_int  = bool(vol.get('posts_intercalar', False))

    if not nome or not trabalho:
        return jsonify({'erro': 'Nome e profissão são obrigatórios'}), 400

    obj_map = {
        'vender':    'Vender produtos/serviços e converter seguidores em clientes',
        'seguidores':'Crescer e atrair novos seguidores qualificados',
        'conectar':  'Gerar engajamento e conexão profunda com a audiência',
        'tudo':      'Vender, crescer e engajar simultaneamente'
    }
    obj_txt = ' + '.join([obj_map.get(o, o) for o in objetivo]) or 'crescer no Instagram'

    # Montar plano
    plan = []
    for day in range(1, days + 1):
        cc = []
        imp = day % 2 != 0
        show_r = tipo in ('reels', 'todos')
        show_p = tipo in ('carrossel', 'todos')
        show_s = tipo in ('stories', 'todos')
        if show_s:
            cc.append({'tipo': 'stories', 'qtd': stories_pd})
        if show_r and (not reels_int or imp):
            for i in range(reels_pd):
                cc.append({'tipo': 'reels', 'idx': i+1})
        if show_p and (not posts_int or not imp):
            for i in range(posts_pd):
                cc.append({'tipo': 'carrossel', 'idx': i+1})
        plan.append({'dia': day, 'cc': cc})

    plan_str = '\n'.join([
        f"Dia {p['dia']}: " + ' + '.join([
            f"{c['qtd']} stories" if c['tipo']=='stories'
            else f"reel {c.get('idx',1)}" if c['tipo']=='reels'
            else f"carrossel/post {c.get('idx',1)}"
            for c in p['cc']
        ]) for p in plan
    ])

    resultado = None

    if ANTHROPIC_KEY:
        prompt = f"""Você é o maior especialista em criação de conteúdo para Instagram do Brasil, mestre em copywriting, storytelling, psicologia do consumidor e algoritmo do Instagram.

PERFIL DO CRIADOR:
- Nome: {nome}
- Profissão: {trabalho}
- Nicho: {nicho}
- Público-alvo: {publico}
- Diferencial: {diferencial}
- Tom de voz: {tom}
- Instagram: {instagram or '@'+nome.lower().replace(' ','')}
- Objetivo: {obj_txt}

PLANO DE CONTEÚDO — {days} dias:
{plan_str}

MISSÃO: Crie roteiros COMPLETOS e MINUCIOSOS, escritos PALAVRA POR PALAVRA, prontos para gravar/publicar.

RETORNE SOMENTE JSON VÁLIDO (sem markdown, sem texto extra):
{{
  "analise": "Análise estratégica personalizada em 2 frases",
  "estrategia": "Estratégia central em 1 frase",
  "dias": [
    {{
      "num": 1,
      "tema": "Tema do dia",
      "conteudos": [

        // STORIES:
        {{
          "tipo": "stories",
          "tipoLabel": "Stories",
          "titulo": "Título da sequência",
          "cta": "CTA final",
          "stories": [
            {{
              "formato": "Vídeo para câmera / Imagem com texto / Enquete / Caixa de perguntas",
              "texto": "TEXTO COMPLETO palavra por palavra com marcações de ação [sorri][pausa][olha câmera]",
              "visual": "Descrição do visual, cenário, roupa, iluminação",
              "enquete": "Texto da enquete (se for enquete, senão vazio)"
            }}
          ]
        }},

        // REELS:
        {{
          "tipo": "reels",
          "tipoLabel": "Reels",
          "titulo": "Título do reel",
          "objetivo": "Objetivo mensurável",
          "gancho": "FRASE EXATA dos primeiros 3 segundos — deve parar o scroll",
          "estrutura": "0-3s: gancho | 3-20s: problema | 20-40s: solução | 40-55s: resultado | 55-60s: cta",
          "roteiro": "ROTEIRO COMPLETO com marcações\\n[0-3s] fala exata...\\n[3-20s] fala exata...\\n[20-40s] fala exata...\\n[40-55s] fala exata...\\n[55-60s] cta falado...",
          "cta": "CTA para legenda",
          "legenda": "Legenda completa com emojis e quebras de linha",
          "hashtags": ["tag1","tag2","tag3","tag4","tag5"],
          "horario": "HH:MM",
          "dica": "Dica específica de produção e edição"
        }},

        // CARROSSEL:
        {{
          "tipo": "carrossel",
          "tipoLabel": "Carrossel",
          "titulo": "Título do carrossel",
          "objetivo": "Objetivo",
          "capa": "TEXTO EXATO da capa — irresistível, faz querer ver mais",
          "slides": [
            "Slide 2: texto completo",
            "Slide 3: texto completo",
            "Slide 4: texto completo",
            "Slide 5: texto completo",
            "Slide 6: texto completo"
          ],
          "cta": "Slide final com CTA completo",
          "legenda": "Legenda completa",
          "hashtags": ["tag1","tag2","tag3","tag4","tag5"],
          "horario": "HH:MM"
        }}

      ]
    }}
  ]
}}

REGRAS CRÍTICAS:
1. Crie EXATAMENTE {days} dias
2. Stories: EXATAMENTE {stories_pd} stories por sequência, cada um com texto completo palavra por palavra
3. Reels: roteiro com [0-3s][3-20s][20-40s][40-55s][55-60s] e CADA PALAVRA falada
4. Carrossel: mínimo 5 slides com texto completo de cada slide
5. Tom obrigatório: {tom}
6. Público: {publico}
7. Diferencial a destacar: {diferencial}
8. Varie temas: autoridade, transformação, bastidores, educação, prova social, conexão, motivação, curiosidade, medo de perder, pertencimento
9. Cada peça deve ser ÚNICA, com abordagem e ângulo diferentes
10. Tudo deve soar natural e autêntico para {nome} como {trabalho}"""

        try:
            resp = requests.post(
                'https://api.anthropic.com/v1/messages',
                headers={
                    'x-api-key': ANTHROPIC_KEY,
                    'anthropic-version': '2023-06-01',
                    'Content-Type': 'application/json'
                },
                json={
                    'model': 'claude-opus-4-5',
                    'max_tokens': 16000,
                    'messages': [{'role': 'user', 'content': prompt}]
                },
                timeout=180
            )
            data = resp.json()
            if 'content' in data:
                txt = ''.join(b.get('text', '') for b in data['content'])
                txt = re.sub(r'```json|```', '', txt).strip()
                s = txt.find('{'); e = txt.rfind('}')
                if s > -1 and e > -1:
                    resultado = json.loads(txt[s:e+1])
        except Exception as ex:
            print(f'API Error: {ex}')

    if not resultado:
        resultado = gerar_demo(nome, trabalho, nicho, publico, diferencial,
                               tom, objetivo, days, tipo, plan,
                               stories_pd, reels_pd, posts_pd, obj_txt)

    # Salvar
    db = get_db()
    db.execute('INSERT INTO roteiros(user_id,payload,resultado) VALUES(?,?,?)',
               (tok['uid'], json.dumps(d), json.dumps(resultado)))
    db.commit()

    return jsonify({'ok': True, 'resultado': resultado})

# ─── HISTÓRICO ────────────────────────────────────────────────────────────────
@app.route('/api/historico', methods=['GET'])
def historico():
    tok = get_token()
    if not tok: return jsonify({'erro': 'Não autorizado'}), 401
    db = get_db()
    rows = db.execute(
        'SELECT id, created FROM roteiros WHERE user_id=? ORDER BY created DESC LIMIT 10',
        (tok['uid'],)
    ).fetchall()
    return jsonify({'historico': [dict(r) for r in rows]})

# ─── STATUS ──────────────────────────────────────────────────────────────────
@app.route('/api/status')
def status():
    return jsonify({
        'ok': True,
        'ia': bool(ANTHROPIC_KEY),
        'modo': 'IA Real' if ANTHROPIC_KEY else 'Demo'
    })

# ─── DEMO GENERATOR ──────────────────────────────────────────────────────────
def gerar_demo(nome, trabalho, nicho, publico, diferencial, tom, objetivo,
               days, tipo, plan, stories_pd, reels_pd, posts_pd, obj_txt):
    temas = [
        'Autoridade e Posicionamento', 'Transformação do Cliente',
        'Bastidores do Trabalho', 'Educação e Valor', 'Conexão com o Público',
        'Dores e Soluções', 'Prova Social e Resultados', 'Motivação e Mentalidade',
        'Curiosidade e Descoberta', 'Pertencimento e Comunidade'
    ]
    fmts_story = ['Vídeo falando para câmera', 'Imagem com texto animado',
                  'Enquete interativa', 'Caixa de perguntas', 'Vídeo tutorial rápido']

    dias_arr = []
    for pi, p in enumerate(plan):
        tema = temas[pi % len(temas)]
        conteudos = []

        for c in p['cc']:
            if c['tipo'] == 'stories':
                stories = []
                for si in range(c['qtd']):
                    fmt = fmts_story[si % len(fmts_story)]
                    if si == 0:
                        txt = (f"[Olha direto para câmera, sorrindo com energia alta]\n\n"
                               f"Oi! Que bom te ver por aqui!\n\n"
                               f"Eu sou {nome}, {trabalho}, e hoje eu vim te contar algo "
                               f"que vai fazer toda a diferença na sua semana.\n\n"
                               f"[Pausa de 1 segundo, aumenta levemente o tom]\n\n"
                               f"Fica comigo que vem coisa boa — prometo que vai valer!")
                    elif si == c['qtd'] - 1:
                        txt = (f"[Tom direto, olhando para câmera com confiança e sorriso]\n\n"
                               f"Então, resumindo tudo que te contei hoje:\n\n"
                               f"✅ Consistência é tudo\n"
                               f"✅ Estratégia define o resultado\n"
                               f"✅ Ação transforma\n\n"
                               f"[Aponta suavemente para câmera]\n\n"
                               f"Se esse conteúdo te ajudou, compartilha com um amigo que "
                               f"precisa ver isso agora!\n\n"
                               f"E clica no link da bio — tem algo especial esperando por você! 👉")
                    elif si == 1:
                        txt = (f"[Tom mais íntimo, se aproximando da câmera]\n\n"
                               f"Deixa eu te contar um segredo que poucos profissionais "
                               f"de {nicho} têm coragem de assumir...\n\n"
                               f"A maioria das pessoas que não alcança resultado "
                               f"não é por falta de talento ou esforço.\n\n"
                               f"É por falta de direção e estratégia.\n\n"
                               f"[Pausa]\n\n"
                               f"E isso muda hoje. Você que está aqui já deu o primeiro passo!")
                    else:
                        txt = (f"[Energia alta, gesticulando naturalmente]\n\n"
                               f"E sabe qual é o ponto que mais muda o jogo em {nicho}?\n\n"
                               f"É {diferencial}.\n\n"
                               f"Quando você entende isso, tudo fica mais simples e os "
                               f"resultados aparecem com muito mais facilidade.\n\n"
                               f"Me conta aqui nos comentários: você já aplica isso? ⬇️")
                    enquete = ''
                    if fmt == 'Enquete interativa':
                        enquete = f"Você já investe em {nicho}?\n✅ Sim! | ❌ Ainda não"
                    stories.append({
                        'formato': fmt,
                        'texto': txt,
                        'visual': (f"Cenário: ambiente profissional ou home office organizado. "
                                   f"Iluminação: frontal suave, sem sombras. "
                                   f"Roupa: profissional mas acessível, que transmita {tom}."),
                        'enquete': enquete
                    })
                conteudos.append({
                    'tipo': 'stories', 'tipoLabel': 'Stories',
                    'titulo': f'Stories — {tema}',
                    'cta': ('Manda mensagem direta! Quero saber o que você achou 💬 '
                            'Responde esse story e me conta sua maior dúvida sobre ' + nicho),
                    'stories': stories
                })

            elif c['tipo'] == 'reels':
                roteiro = (
                    f"[0-3s — GANCHO]\n"
                    f"[Para tudo, olha direto para câmera com expressão impactante]\n"
                    f"\"Se você é {publico.split()[:4] and ' '.join(publico.split()[:5]) or 'alguém que quer crescer'}, "
                    f"o que vou te mostrar agora vai mudar completamente o seu resultado.\"\n\n"
                    f"[3-20s — PROBLEMA + AGITAÇÃO]\n"
                    f"[Muda levemente o ângulo, tom mais próximo e empático]\n"
                    f"\"Sabe aquela sensação de se dedicar 100%, fazer tudo certo — "
                    f"e mesmo assim não ver o resultado que você merece?\n\n"
                    f"Eu sei exatamente como isso é. Já vivi isso.\n\n"
                    f"E descobri que o problema, na maioria das vezes, não é esforço. "
                    f"É estratégia. É direção.\"\n\n"
                    f"[20-40s — SOLUÇÃO COM MÉTODO]\n"
                    f"[Tom de autoridade, gesticula naturalmente, postura aberta]\n"
                    f"\"Quando eu descobri {diferencial}, tudo mudou.\n\n"
                    f"E é exatamente isso que eu faço com cada cliente:\n\n"
                    f"Primeiro — identificamos onde está o bloqueio real.\n"
                    f"Segundo — criamos um plano personalizado e direto ao ponto.\n"
                    f"Terceiro — executamos com consistência até o resultado aparecer.\"\n\n"
                    f"[40-55s — RESULTADO + TRANSFORMAÇÃO]\n"
                    f"[Sorriso genuíno, energia positiva, tom inspirador]\n"
                    f"\"Quando isso acontece, a transformação é real.\n\n"
                    f"Não estou falando de teoria. Estou falando de resultado "
                    f"que você pode ter também — seja você quem for, de onde quer que esteja.\"\n\n"
                    f"[55-60s — CTA FALADO]\n"
                    f"[Aponta para câmera com confiança e sorriso]\n"
                    f"\"Salva esse vídeo, compartilha com quem precisa e me segue — "
                    f"tem muito mais conteúdo estratégico como esse te esperando aqui!\""
                )
                conteudos.append({
                    'tipo': 'reels', 'tipoLabel': 'Reels',
                    'titulo': f'Reel {c.get("idx",1)}: {tema}',
                    'objetivo': f'Estabelecer autoridade em {nicho} e gerar salvamentos',
                    'gancho': (f'[Pausa. Olha câmera] "{nome.split()[0]}! '
                               f'Eu preciso te contar algo que ninguém em {nicho} '
                               f'tem coragem de falar."'),
                    'estrutura': '0-3s: Gancho | 3-20s: Problema+Agitação | 20-40s: Solução+Método | 40-55s: Resultado | 55-60s: CTA',
                    'roteiro': roteiro,
                    'cta': 'Salva esse vídeo e compartilha com quem precisa ver isso! 💡',
                    'legenda': (f"{nome} te conta o que ninguém fala sobre {nicho} 👇\n\n"
                                f"Se você quer {obj_txt.split('+')[0].strip()}, esse vídeo é pra você.\n\n"
                                f"✅ Salva para não esquecer\n"
                                f"✅ Compartilha com quem está travado\n"
                                f"✅ Segue para mais conteúdos estratégicos\n\n"
                                f"⬇️ Comenta aqui: o que mais te tocou?"),
                    'hashtags': [
                        trabalho.lower().replace(' ', ''),
                        nicho.lower().replace(' ', ''),
                        'marketingdigital', 'conteudoinstagram', 'empreendedor'
                    ],
                    'horario': '19:00',
                    'dica': ('Grave com iluminação frontal (ring light ou luz natural). '
                             'Cortes a cada 2-3s na edição. Legendas sempre ativas (+40% alcance). '
                             'Grave 3 takes e use o melhor. Thumbnail: expressão de impacto.')
                })

            else:  # carrossel
                conteudos.append({
                    'tipo': 'carrossel', 'tipoLabel': 'Carrossel',
                    'titulo': f'Carrossel {c.get("idx",1)}: {tema}',
                    'objetivo': f'Educar {publico[:40]} e gerar salvamentos',
                    'capa': (f"[CAPA]\n\n"
                             f"\"O guia definitivo para {publico.split()[:4] and ' '.join(publico.split()[:4]) or 'quem quer resultado'} "
                             f"em {nicho}\"\n\n📌 SALVA ESSE POST — você vai querer reler isso"),
                    'slides': [
                        (f"[SLIDE 2 — INTRODUÇÃO]\n\n"
                         f"Se você chegou até aqui, é porque está buscando mais.\n\n"
                         f"Mais resultado. Mais clareza. Mais consistência.\n\n"
                         f"Eu, {nome}, tenho ajudado {publico[:35] or 'pessoas'} a "
                         f"alcançar exatamente isso.\n\nDesliza para ver como 👉"),
                        (f"[SLIDE 3 — FUNDAMENTO 1]\n\n"
                         f"✅ FUNDAMENTO 1: Clareza antes de tudo\n\n"
                         f"Antes de qualquer estratégia, você precisa saber:\n"
                         f"→ Quem você é\n→ Para quem você fala\n→ Que problema você resolve\n\n"
                         f"{diferencial} — este é seu diferencial e você precisa comunicá-lo com clareza."),
                        (f"[SLIDE 4 — FUNDAMENTO 2]\n\n"
                         f"✅ FUNDAMENTO 2: Consistência bate talento\n\n"
                         f"O maior erro de quem não alcança resultado é a inconsistência.\n\n"
                         f"Não precisa ser perfeito. Precisa aparecer todos os dias.\n\n"
                         f"Cada dia que você aparece = um tijolo a mais na parede da sua autoridade em {nicho}."),
                        (f"[SLIDE 5 — FUNDAMENTO 3]\n\n"
                         f"✅ FUNDAMENTO 3: Conecte antes de vender\n\n"
                         f"As pessoas compram de quem confiam.\n\n"
                         f"Confiança se constrói com:\n"
                         f"→ Histórias reais e vulneráveis\n"
                         f"→ Resultados de clientes reais\n"
                         f"→ Conteúdo de valor gratuito\n\n"
                         f"A venda é consequência natural da conexão."),
                        (f"[SLIDE 6 — TRANSFORMAÇÃO]\n\n"
                         f"💡 QUANDO VOCÊ APLICA OS 3 FUNDAMENTOS:\n\n"
                         f"📈 Sua audiência cresce organicamente\n"
                         f"💬 Seu engajamento dispara\n"
                         f"💰 Suas vendas acontecem com naturalidade\n"
                         f"⭐ Você vira referência em {nicho}\n\n"
                         f"Isso não é teoria. É o que eu vejo acontecer com cada {publico[:25] or 'cliente'} que aplica.")
                    ],
                    'cta': (f"[SLIDE FINAL]\n\n"
                            f"🎯 SEU PRÓXIMO PASSO:\n\n"
                            f"Se você quer um plano personalizado comigo para {nicho}...\n\n"
                            f"👉 Me manda mensagem com a palavra \"{tema.split()[0].upper()}\"\n\n"
                            f"Vou te responder pessoalmente!\n\n"
                            f"💾 Salva esse carrossel para reler sempre que precisar de clareza!"),
                    'legenda': (f"O que ninguém te conta sobre {nicho} 👇\n\n"
                                f"Esse carrossel tem tudo que você precisa para começar hoje.\n\n"
                                f"✅ Salva para não perder\n✅ Compartilha com quem está travado\n\n"
                                f"👇 Qual slide te ajudou mais? Comenta o número!"),
                    'hashtags': [
                        nicho.lower().replace(' ', ''),
                        trabalho.lower().replace(' ', ''),
                        'carrossel', 'marketingdigital', 'empreendedor'
                    ],
                    'horario': '12:00'
                })

        dias_arr.append({'num': p['dia'], 'tema': tema, 'conteudos': conteudos})

    om = {'vender': 'Vender', 'seguidores': 'Crescer', 'conectar': 'Engajar', 'tudo': 'Tudo'}
    return {
        'analise': (f"{nome} como {trabalho} tem um potencial enorme no Instagram. "
                    f"Seu público está buscando exatamente o que você tem a oferecer, "
                    f"e com esse plano de conteúdo estratégico você vai construir autoridade "
                    f"e alcançar {' e '.join([om.get(o,o) for o in objetivo]) or 'seus objetivos'} de forma acelerada."),
        'estrategia': (f"Conteúdo de autoridade + conexão genuína + consistência diária "
                       f"para {obj_txt}."),
        'dias': dias_arr
    }

# ─── STATIC ──────────────────────────────────────────────────────────────────
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    if path and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, 'index.html')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f'🚀 Mentoria M10k rodando na porta {port}')
    print(f'🤖 IA: {"✅ Real (Anthropic)" if ANTHROPIC_KEY else "⚠️ Demo (sem API key)"}')
    app.run(host='0.0.0.0', port=port, debug=False)

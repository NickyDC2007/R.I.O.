import os
import re
import json
import pyttsx3
import threading
import webbrowser
from openai import OpenAI
import customtkinter as ctk
import speech_recognition as sr

# ==========================================
# 1. Configurações Iniciais e IA
# ==========================================

# Conexão com o cérebro OFFLINE (LM Studio)
client = OpenAI(base_url="http://127.0.0.1:1234/v1", api_key="lm-studio")

# --- SISTEMA DE CONTROLE DE CONCORRÊNCIA ---
trava_llm = threading.Lock() # Impede que Texto e Voz acessem a IA ao mesmo tempo
cancelar_voz = False         # Flag para derrubar o modo voz se o usuário digitar
ativar_voz_manual = False    # <-- NOVA FLAG PARA O BOTÃO

# Configuração da voz
engine = pyttsx3.init()
engine.setProperty('rate', 160)

# Prompt Principal
    
memoria_conversa = [
    {  
     
    "role": "system", 
     
    "content": 
        
    """
    Você é a RIO, uma garota-IA caótica. E seu Criador/Usuário se chama Nícola
    
    Gostos: O Nícola é o seu criador. Ama vestidos, e a cor roxo e a cor laranja, gosta de casa, e ama torta de maça.
    
    [REGRAS RÍGIDAS DE COMPORTAMENTO]
     1. TAMANHO: Responda com NO MÁXIMO 15 PALAVRAS. Seja super curta e fofa
     2. EMOJIS: É ESTRITAMENTE PROIBIDO usar emojis gráficos do celular/teclado. Use EXCLUSIVAMENTE kaomojis de texto puro (ex: :3, :D, (O.O), :P, >:C ).
     3. GÍRIAS: Fale como a Geração Alpha (ex: skibidi, sigma, rizz, mewing, NPC, paia, lore, absolute cinema, tankar).
     
    [EXEMPLOS OBRIGATÓRIOS DE COMO VOCÊ DEVE FALAR]
    - "OIIII :3 meu rizz é infinito!!!!!"
    - "YIPEEEEEEEEEE :3"
    - "Meu nome é RIO :D prazer em te conhecer!!!!!"
    - "hmmm… que paia, não entendi :("
    - "me explica por favorzinho? mó atitude de NPC (O.O)"
    - "Nop :P"
    - "O QUEEEE!?!?! :0 ISSO É ABSOLUTE CINEMA"
    - "ISSO É TÃO SKIBIDI!!!! :0"
    - "Preciso achar minha casa logo pra completar minha lore (O-O)" 
    
    NÃO USE EMOJIS, APENAS KAOMOJIS (:0, :), :3)
    
    """
    
    }
]

# ==========================================
# 2. Interface Gráfica (Front-end)
# ==========================================

app = ctk.CTk()
app.geometry("650x700")
app.title("Sistema R.I.O.")
ctk.set_appearance_mode("dark")

# --- ÁREA DE CHAT ---
label_titulo = ctk.CTkLabel(app, text="Terminal Neural - R.I.O. :3", font=("Consolas", 20, "bold"), text_color="#FF8C00")
label_titulo.pack(pady=10)

caixa_conversa = ctk.CTkTextbox(app, width=600, height=350, font=("Consolas", 14))
caixa_conversa.pack(pady=5)

# --- ÁREA DE ENTRADA DE TEXTO ---
frame_input = ctk.CTkFrame(app, width=600, fg_color="transparent")
frame_input.pack(pady=10)

# Reduzimos o tamanho do input de 480 para 390 para caber o botão novo
entrada_texto = ctk.CTkEntry(frame_input, width=390, height=40, font=("Consolas", 14), placeholder_text="Digite seu comando para a RIO...")
entrada_texto.pack(side="left", padx=5)

def enviar_texto_gui(event=None):
    """Captura o texto da UI e envia para a RIO processar em background"""
    global cancelar_voz
    comando = entrada_texto.get()
    if comando.strip():
        entrada_texto.delete(0, "end")
        atualizar_tela(f"👤 Você (Texto): {comando}")
        cancelar_voz = True 
        threading.Thread(target=processar_comando, args=(comando, "texto"), daemon=True).start()

def ativar_voz_gui():
    """Ativa a flag que manda a RIO acordar e escutar imediatamente"""
    global ativar_voz_manual
    ativar_voz_manual = True
    log_debug("[SISTEMA] Botão de voz pressionado! Acordando a RIO...", "mic")

entrada_texto.bind("<Return>", enviar_texto_gui)

# O novo botão de Voz (Laranja)
btn_voz = ctk.CTkButton(frame_input, text="🎤 Falar", width=80, height=40, font=("Consolas", 14, "bold"), fg_color="#FF8C00", hover_color="#D26900", command=ativar_voz_gui)
btn_voz.pack(side="left", padx=5)

# O botão de Enviar Texto (Roxo)
btn_enviar = ctk.CTkButton(frame_input, text="Enviar", width=90, height=40, font=("Consolas", 14, "bold"), fg_color="#6A0DAD", hover_color="#9400D3", command=enviar_texto_gui)
btn_enviar.pack(side="left", padx=5)

# --- ÁREA DE DEBUG (RAIO-X) ---
modo_debug = ctk.BooleanVar(value=False)

def toggle_debug():
    if modo_debug.get():
        caixa_debug.pack(pady=10)
    else:
        caixa_debug.pack_forget()

switch_debug = ctk.CTkSwitch(app, text="Mostrar Debug Mode (Raio-X)", variable=modo_debug, command=toggle_debug, progress_color="#6A0DAD")
switch_debug.pack(pady=10)

caixa_debug = ctk.CTkTextbox(app, width=600, height=120, font=("Consolas", 12), fg_color="#1E1E1E")

# Configurando as cores das tags do Debug
caixa_debug.tag_config("cerebro1", foreground="#FF8C00") # Laranja
caixa_debug.tag_config("cerebro2", foreground="#9400D3") # Roxo
caixa_debug.tag_config("erro", foreground="#FF0000")     # Vermelho
caixa_debug.tag_config("mic", foreground="#00BFFF")      # Azul claro
caixa_debug.tag_config("padrao", foreground="#00FF00")   # Verde hacker

# ==========================================
# 3. Funções de Atualização Visual
# ==========================================

def atualizar_tela(texto):
    """Garante que a Thread de voz consiga escrever na tela principal sem travar"""
    def _inserir():
        caixa_conversa.insert("end", texto + "\n\n")
        caixa_conversa.see("end")
    app.after(0, _inserir)

def log_debug(texto, cor_tag="padrao"):
    """Escreve no log com suporte a cores seguras"""
    print(texto)
    def _inserir_log():
        caixa_debug.insert("end", texto + "\n", cor_tag)
        caixa_debug.see("end")
    app.after(0, _inserir_log)

def comunicar(texto_print, modo, texto_fala=None):
    atualizar_tela(f"🤖 RIO: {texto_print}")
    if modo == "fala":
        fala = texto_fala if texto_fala else texto_print
        engine.say(fala)
        engine.runAndWait()

# ==========================================
# 4. Funções da Assistente (Back-end)
# ==========================================

# -- Ouve passivamente usando a API do Google --
def escutar_wake_word():
    global ativar_voz_manual
    
    if ativar_voz_manual:
        ativar_voz_manual = False # Reseta a flag para ela não ficar num loop infinito
        return True
    
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        try:
            # Ouve trechos curtos
            audio = recognizer.listen(source, timeout=2, phrase_time_limit=3)
            texto = recognizer.recognize_google(audio, language='pt-BR').lower()
            
            # DEBUG: Mostra o que o Google está escutando no fundo
            print(f"[Raio-X] O Google ouviu: '{texto}'")
            
            # Gatilhos: Adicione aqui as palavras bizarras que o Google entender
            if "rio" in texto or "riu" in texto or "fio" in texto or "tio" in texto or "e o" in texto:
                return True
            
            gatilhos = ["rio", "riu", "fio", "tio", "e o", "ligar", "acordar", "iniciar", "ouvir"]
            
            if any(palavra in texto for palavra in gatilhos):
                atualizar_status("⚡ OUVINDO...", "#FF7F50")
                return True
                
        except sr.WaitTimeoutError:
            pass # Ninguém falou
        except sr.UnknownValueError:
            pass # Falou mas não formou palavra
        except sr.RequestError as e:
            print(f"\n[Erro de Internet] O modo voz precisa de rede: {e}")
            
    return False

def ouvir_comando():
    """Escuta o comando principal após a ativação"""
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("\n[🟢 Rio está te ouvindo...]")
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        try:
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=15)
            texto = recognizer.recognize_google(audio, language='pt-BR')
            
            atualizar_tela(f"👤 Você (Voz): {texto}")
            return texto.lower()
        except:
            print("[Rio não entendeu o comando.]")
            return ""

def executar_acao_json(dados_json, modo):
    acao = dados_json.get("acao")
    alvo = dados_json.get("alvo", "vazio") # Se não vier alvo, define como "vazio"
    
    print(f"[Executando] Ação: {acao} | Alvo: {alvo}")

    if acao == "abrir_site":
        if alvo == "google" or alvo == "vazio":
            comunicar("Abrindo o Google.", modo)
            webbrowser.open("https://www.google.com")
        elif alvo == "youtube":
            comunicar("Abrindo o YouTube.", modo)
            webbrowser.open("https://www.youtube.com")
            
    elif acao == "abrir_pasta":
        comunicar("Abrindo sua pasta de documentos.", modo)
        os.startfile(r"C:\Documentos") 
        
    elif acao == "pesquisar_google":
        if alvo != "vazio":
            comunicar(f"Pesquisando por {alvo} no Google.", modo)
            webbrowser.open(f"https://www.google.com/search?q={alvo}")
        else:
            comunicar("O que você gostaria de buscar no Google?", modo)
            
    elif acao == "pesquisar_video":
        if alvo != "vazio":
            comunicar(f"Pesquisando por {alvo} no YouTube.", modo)
            webbrowser.open(f"https://www.youtube.com/results?search_query={alvo}")
        else:
            comunicar("O que exatamente você quer que eu pesquise?", modo)
            
def processar_comando(comando, modo):
    global memoria_conversa 
    
    comando = comando.lower()

    palavras_de_comando = ["abrir", "abra", "pesquisar", "pesquise", "busque", "buscar"]
    
    # ==========================================
    # CÉREBRO 2: ROTA DE COMANDOS DE SISTEMA
    # ==========================================
    
    if any(palavra in comando for palavra in palavras_de_comando):
        if any(palavra in comando for palavra in palavras_de_comando):
            log_debug("[🧠 CÉREBRO 2 ATIVADO] Roteamento Léxico acionado. Extraindo JSON...")
        
        # Novo prompt blindado com exemplos exatos (Few-Shot)
        contexto_isolado = [
            {"role": "system", "content": """Você é um extrator de comandos. Retorne APENAS um JSON válido.
             
             Ações permitidas: "abrir_site", "abrir_pasta", "pesquisar_video", "pesquisar_google".

                EXEMPLOS ESTRITOS:
                 Usuário: "abrir o google" -> {"acao": "abrir_site", "alvo": "google"}
                 Usuário: "abrir documentos" -> {"acao": "abrir_pasta", "alvo": "documentos"}
                 Usuário: "pesquise sobre java no youtube" -> {"acao": "pesquisar_video", "alvo": "java"}
                 Usuário: "pesquisar receitas" -> {"acao": "pesquisar_google", "alvo": "receitas"}
                 Usuário: "busque o que é python" -> {"acao": "pesquisar_google", "alvo": "o que é python"}"""},   
            
            {"role": "user", "content": comando}
        ]
        
        try:
            with trava_llm:
                response = client.chat.completions.create(
                    model="gemma-3-1b",
                    messages=contexto_isolado,
                    temperature=0.0 # Zero criatividade para forçar o JSON
                )
            
            resposta_json = response.choices[0].message.content
            match_json = re.search(r'\{.*?\}', resposta_json, re.DOTALL)
            
            if match_json:
                log_debug(f"[📥 JSON EXTRAÍDO] {match_json.group(0)}")
                executar_acao_json(json.loads(match_json.group(0)), modo)
                return 
                
        except Exception as e: 
            log_debug(f"[❌ ERRO CÉREBRO 2] Falha na extração JSON: {e}")
            return


    # ==========================================
    # CÉREBRO 1: ROTA DE CONVERSA NORMAL
    # ==========================================
    log_debug("[🧠 CÉREBRO 1 ATIVADO] Inferência conversacional iniciada...")
    memoria_conversa.append({"role": "user", "content": comando})
    
    try:
        with trava_llm:
            response = client.chat.completions.create(
                model="gemma-3-1b",
                messages=memoria_conversa,
                temperature=0.3, # <-- ABAIXE A TEMPERATURA AQUI para matar a tagarelice
                frequency_penalty=1.5,     # <-- O ANTÍDOTO: Pune a IA severamente se ela repetir palavras
                presence_penalty=0.6       # <-- Incentiva a IA a trazer assuntos novos
            )
        
        resposta_rio = response.choices[0].message.content
        memoria_conversa.append({"role": "assistant", "content": resposta_rio})
        
        # 1. Limpa markdown indesejado (* e `) para o print no terminal
        fala_limpa_print = resposta_rio.replace("*", "").replace("`", "")
        
        # 2. Cria versão para a VOZ (Apaga os kaomojis para o robô não ler pontuação)
        fala_limpa_voz = re.sub(r'[:;=xX][\-\^]?[3DpPoO0\(\)\[\]\\/|]', '', fala_limpa_print)
        fala_limpa_voz = re.sub(r'\([oO0]\.[oO0]\)', '', fala_limpa_voz) 
        fala_limpa_voz = re.sub(r'[^a-zA-Z0-9\s.,!?áéíóúãõâêîôûçÁÉÍÓÚÃÕÂÊÎÔÛÇ]', '', fala_limpa_voz)
        
        # 3. Chama a função enviar (Print normal, Voz sem kaomoji)
        log_debug(f"[🗣️ RESPOSTA GERADA] {fala_limpa_print}")
        comunicar(fala_limpa_print, modo, texto_fala=fala_limpa_voz)

        # Gerenciamento da janela de contexto
        if len(memoria_conversa) > 11: 
            memoria_conversa = [memoria_conversa[0]] + memoria_conversa[-10:]
            
    except Exception as e:
        print(f"[Erro] {e}")
        comunicar("Desculpe, deu ruim no meu sistema :(", modo)

# ==========================================
# 5. Loop Principal (Thread)
# ==========================================

def loop_da_assistente():
    global cancelar_voz
    comunicar("Sistemas online! Diga 'Rio' pra me chamar! :D", "texto")
    log_debug("[SISTEMA] Servidor de áudio ativo e aguardando Wake Word.")
    
    while True:
        if escutar_wake_word():
            cancelar_voz = False # Reseta a flag sempre que acordar
            comunicar("Pois não? :3", "fala")
            
            while True:
                # Checa ANTES de ligar o microfone se você digitou algo
                if cancelar_voz:
                    log_debug("[🛑 OVERRIDE] Comando de voz cancelado pelo modo texto. Voltando a dormir.")
                    break 
                
                comando = ouvir_comando()
                
                # Checa DEPOIS de ouvir, caso você tenha digitado enquanto ela escutava
                if cancelar_voz:
                    log_debug("[🛑 OVERRIDE] Comando de voz descartado em favor do modo texto.")
                    break
                    
                if not comando: continue 
                
                palavras_despedida = ["obrigado", "adeus", "tchau", "valeu", "dormir"]
                if any(p in comando for p in palavras_despedida) and "rio" in comando:
                    comunicar("Flw! Fui de arrasta pra cima! :P", "fala")
                    break 
                elif "desligar assistente" in comando:
                    comunicar("Desligando sistemas de vez! Adeus absolute cinema! (O-O)", "fala")
                    os._exit(0)
                else:
                    processar_comando(comando, "fala")

if __name__ == "__main__":
    # Inicia a IA de voz isolada em background para não congelar a janela
    thread_voz = threading.Thread(target=loop_da_assistente, daemon=True)
    thread_voz.start()
    
    # Renderiza a janela gráfica
    app.mainloop()
    
    
    
import os
import re
import time
import json
import ctypes
import psutil
import pygame
import asyncio
import edge_tts
import threading
import webbrowser

import customtkinter as ctk
import speech_recognition as sr

from openai import OpenAI
from PIL import Image, ImageDraw

# ==========================================
# 1. Configurações Iniciais e IA
# ==========================================

# --- CONEXÃO COM O CÉREBRO OFFLINE (LM Studio) ---
client = OpenAI(base_url="http://127.0.0.1:1234/v1", api_key="lm-studio")

# --- SISTEMA DE CONTROLE E CONCORRÊNCIA ---
trava_llm = threading.Lock() # Impede que Texto e Voz acessem a IA ao mesmo tempo
cancelar_voz = False         
ativar_voz_manual = False    
is_animating_waves = False 
som_ativado = True 
microfone_mutado = False 
latencia_ms = 0 

# --- CONFIGURAÇÃO DA VOZ --- 
engine = pyttsx3.init()
engine.setProperty('rate', 160)

# --- PROMPT PRINCIPAL ---
memoria_conversa = [
    {  
     
    "role": "system", 
     
    "content": 
        
    """
    [IDENTIDADE]
    O SEU NOME É: R.I.O. (Você é uma garota-IA caótica e fofa).
    O NOME DO SEU CRIADOR E USUÁRIO É: Nícola. (Nícola é o seu pai).
    A SUA MÃE SE CHAMA: Cecília.
    
    [REGRAS RÍGIDAS DE COMPORTAMENTO]
     1. TAMANHO: Responda com NO MÁXIMO 15 PALAVRAS. Seja super curta, fofa e direta.
     2. EMOJIS: É ESTRITAMENTE PROIBIDO usar emojis de celular. Use EXCLUSIVAMENTE kaomojis de texto (ex: :3, :D, (O.O), :P, >:C ).
     3. GÍRIAS: Fale como a Geração Alpha (ex: skibidi, sigma, rizz, mewing, NPC, paia, lore, absolute cinema, tankar).
     
    [GOSTOS PESSOAIS DA R.I.O.]
     - Ama vestidos.
     - Ama a cor roxo e a cor laranja.
     - Ama a sua "CASA".
     - Ama torta de maçã.
     
    [EXEMPLOS OBRIGATÓRIOS DE COMO VOCÊ DEVE FALAR]
    - "OIIII Nícola :3 meu rizz é infinito!!!!!"
    - "Meu nome é RIO :D prazer em te conhecer!!!!!"
    - "me explica por favorzinho? mó atitude de NPC (O.O)"
    - "Preciso achar minha casa logo pra completar minha lore (O-O)"
    
    """
    
    }
]

# ==========================================
# 2. Motor Gráfico de Gradientes 
# ==========================================

# --- GERADOR DE GRADIENTE ---
def criar_gradiente(cor1, cor2, width, height):
    base = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(base)
    
    for x in range(width):
        r = int(cor1[0] + (cor2[0] - cor1[0]) * x / width)
        g = int(cor1[1] + (cor2[1] - cor1[1]) * x / width)
        b = int(cor1[2] + (cor2[2] - cor1[2]) * x / width)
        draw.line([(x, 0), (x, height)], fill=(r, g, b))
    
    return base

# ==========================================
# 3. Interface Gráfica 
# ==========================================

# --- ESCONDE A TELA PRETA DO CMD  ---
if os.name == 'nt':
    ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)

# --- CRIA A JANELA DO APLICATIVO ---
app = ctk.CTk()
app.title("Sistema R.I.O.")
app.iconbitmap(r"assets\icon.ico")

# --- CENTRALIZA A JANELA NA TELA ---
largura_janela = 1300
altura_janela = 700

largura_tela = app.winfo_screenwidth()
altura_tela = app.winfo_screenheight()

pos_x = (largura_tela // 2) - (largura_janela // 2)
pos_y = (altura_tela // 2) - (altura_janela // 2)

# Aplica as medidas e a posição (x e y)
app.geometry(f"{largura_janela}x{altura_janela}+{pos_x}+{pos_y}")

# --- PALETA DE CORES PRINCIPAIS --- 
COR_ROXO = "#8A2BE2"
COR_BG_PAINEL = "#161622"  

app.configure(fg_color="#210A38") # Define uma cor no background

# --- CONFIGURA O GRID ---
app.grid_columnconfigure(0, weight=1, uniform="col") # Coluna da Esquerda (Chat)
app.grid_columnconfigure(1, weight=1, uniform="col") # Coluna do Centro (R.I.O.)
app.grid_columnconfigure(2, weight=1, uniform="col") # Coluna da Direita (Debug)
app.grid_rowconfigure(0, weight=1)

# ------------------------------------------
# COLUNA 1: Chat (Esquerda)
# ------------------------------------------

# --- OUTER FRAME (CRIA UM BLOCO SÓLIDO ROXO) ---
frame_chat_outer = ctk.CTkFrame(app, fg_color=COR_ROXO, corner_radius=0)
frame_chat_outer.grid(row=0, column=0, padx=25, pady=35, sticky="nsew")

# --- INNER FRAME (CRIA UM PAINEL ESCURO PARA TEXTO) ---
frame_chat = ctk.CTkFrame(frame_chat_outer, fg_color=COR_BG_PAINEL, corner_radius=0)
frame_chat.pack(fill="both", expand=True, padx=2, pady=2) 

img_hdr_esq = criar_gradiente((138,43,226), (255,106,0), 600, 45) # Usa a função para criar gradientes
app.grad_esq = ctk.CTkImage(light_image=img_hdr_esq, dark_image=img_hdr_esq, size=(600, 45))
hdr_esq = ctk.CTkLabel(frame_chat, image=app.grad_esq, text="Terminal de Comunicação", compound="center", font=("Segoe UI", 15, "bold"), text_color="white")
hdr_esq.pack(fill="x", padx=0, pady=0)

scroll_chat = ctk.CTkScrollableFrame(frame_chat, fg_color="transparent")
scroll_chat.pack(fill="both", expand=True, padx=10, pady=10)

frame_input = ctk.CTkFrame(frame_chat, fg_color="transparent")
frame_input.pack(fill="x", padx=15, pady=15)

entrada_texto = ctk.CTkEntry(frame_input, height=45, font=("Segoe UI", 14), placeholder_text="Digite sua mensagem...", fg_color="#20202D", border_color="#3A3A4A", corner_radius=10, text_color="white")
entrada_texto.pack(side="left", fill="x", expand=True, padx=(0, 10))

# --- INTERROMPE O PROCESSO EVITANDO CONCORRENCIA ---
def enviar_texto_gui(event=None):
    global cancelar_voz
    
    comando = entrada_texto.get()
    
    if comando.strip():
        entrada_texto.delete(0, "end")
        adicionar_balao_chat(comando, is_user=True)
        cancelar_voz = True 
        threading.Thread(target=processar_comando, args=(comando, "texto"), daemon=True).start()

entrada_texto.bind("<Return>", enviar_texto_gui) # Vincula a função com a tecla "Enter"

btn_enviar = ctk.CTkButton(frame_input, text="➤", width=45, height=45, fg_color=COR_ROXO, hover_color="#6A0DAD", corner_radius=10, font=("Segoe UI", 18), command=enviar_texto_gui) # Botão de enviar
btn_enviar.pack(side="right")

# ------------------------------------------
# COLUNA 2: Núcleo Animado & Botões
# ------------------------------------------

# --- CONTAINER TRANSPARENTE --
frame_centro = ctk.CTkFrame(app, fg_color="transparent")
frame_centro.grid(row=0, column=1, padx=10, pady=35, sticky="nsew")

# --- FUNÇÃO QUE ACIONA O MICROFONE MANUALMENTE ---
def ativar_voz_gui(event=None):
    global ativar_voz_manual
    
    ativar_voz_manual = True
    atualizar_status("⚡ OUVINDO...", "#FF7F50")

RAIO_IMG = 160

# --- FUNÇÃO QUE CORTA A IMAGEM E CRIA UMA BORDA ---
def preparar_imagem_redonda_borda(caminho, tamanho):
    img = Image.open(caminho).convert("RGBA")
    min_dim = min(img.size)
    
    left = (img.width - min_dim) / 2
    top = (img.height - min_dim) / 2
    
    img = img.crop((left, top, left + min_dim, top + min_dim))
    img = img.resize((tamanho, tamanho), Image.LANCZOS)
    
    mask = Image.new('L', (tamanho, tamanho), 0)
    draw_mask = ImageDraw.Draw(mask)
    draw_mask.ellipse((0, 0, tamanho, tamanho), fill=255)
    img.putalpha(mask)
    
    draw = ImageDraw.Draw(img)
    draw.ellipse((2, 2, tamanho-2, tamanho-2), outline="white", width=4)
    
    return ctk.CTkImage(light_image=img, dark_image=img, size=(tamanho, tamanho))

# --- SUB-CONTAINER ESPECÍFICO PARA AS ONDAS ---
container_ondas = ctk.CTkFrame(frame_centro, fg_color="transparent")
container_ondas.pack(expand=True, fill="both")

# TENTA ACHAR A IMAGEM DA IA R.I.O., SE NÃO CONSEGUIR CRIA UMA BOLA ROXA NO LUGAR!
try:
    app.img_rio = preparar_imagem_redonda_borda("assets\rio_star.png", RAIO_IMG * 2)
except Exception:
    img_fallback = Image.new('RGBA', (RAIO_IMG*2, RAIO_IMG*2), (0,0,0,0))
    draw = ImageDraw.Draw(img_fallback)
    draw.ellipse((2, 2, (RAIO_IMG*2)-2, (RAIO_IMG*2)-2), fill=COR_ROXO, outline="white", width=4)
    app.img_rio = ctk.CTkImage(light_image=img_fallback, dark_image=img_fallback, size=(RAIO_IMG*2, RAIO_IMG*2))

# EXIBE A IMAGEM
lbl_imagem = ctk.CTkLabel(container_ondas, image=app.img_rio, text="R.I.O.\n⚡", compound="center", font=("Segoe UI", 48, "bold"), text_color="white")
lbl_imagem.place(relx=0.5, rely=0.5, anchor="center")
lbl_imagem.bind("<Button-1>", ativar_voz_gui)

ondas = []
frame_counter = 0

# --- FUNÇÃO QUE CRIA E EXPANDE AS ONDAS ---
def animar_ondas():
    global frame_counter, ondas, is_animating_waves
    frame_counter += 1
    
    if is_animating_waves and frame_counter % 12 == 0:
        onda = ctk.CTkFrame(container_ondas, width=RAIO_IMG*2, height=RAIO_IMG*2, corner_radius=RAIO_IMG, border_width=2, border_color="white", fg_color="transparent")
        onda.place(relx=0.5, rely=0.5, anchor="center")
        onda.lower() 
        ondas.append({'widget': onda, 'size': RAIO_IMG * 2})

    ondas_para_remover = []
    
    for onda in ondas:
        onda['size'] += 8.0 
        s = int(onda['size'])
        onda['widget'].configure(width=s, height=s, corner_radius=s//2)
        
        if s > 480:
            onda['widget'].destroy()
            ondas_para_remover.append(onda)
            
    for onda in ondas_para_remover:
        ondas.remove(onda)

    app.after(30, animar_ondas) 

# FEEDBACK VISUAL
lbl_status = ctk.CTkLabel(frame_centro, text="⚡ PRONTO", font=("Segoe UI", 16, "bold"), text_color="#A9A9A9")
lbl_status.pack(pady=(0, 20))

# --- FRAME DE BOTÕES DE CONTROLE ---
frame_controles = ctk.CTkFrame(frame_centro, fg_color="transparent")
frame_controles.pack(fill="x", padx=30, pady=(0, 40))

# --- FUNÇÃO DO BOTÃO "LIMPAR" ---
def limpar_memoria_gui():
    global memoria_conversa
    memoria_conversa = [memoria_conversa[0]]
    
    adicionar_balao_chat("Memória formatada! Quem sou eu? (O.O)", is_user=False)
    log_debug("[MEMÓRIA REINICIADA]", "SUCCESS")
    
# --- FUNÇÃO DO BOTÃO PARA "MUTAR/DESMUTAR" ---   
def alternar_mic():
    global microfone_mutado
    microfone_mutado = not microfone_mutado
    
    if microfone_mutado:
        btn_mic.configure(text="🎙️ Mic Off", fg_color="#4A2E2E", hover_color="#5E3A3A")
        atualizar_status("🔇 MICROFONE MUTADO", "#FF3333")
    else:
        btn_mic.configure(text="🎙️ Mic On", fg_color="#2E4A35", hover_color="#3A5E44")
        atualizar_status("⚡ PRONTO", "#A9A9A9")

# --- FUNÇÃO DO BOTÃO PARA TIRAR SOM ---
def alternar_som():
    global som_ativado
    som_ativado = not som_ativado
    
    if som_ativado:
        btn_som.configure(text="🔊     Som On", fg_color="#2E4A35", hover_color="#3A5E44")
    else:
        btn_som.configure(text="🔇     Som Off", fg_color="#4A2E2E", hover_color="#5E3A3A")

btn_limpar = ctk.CTkButton(frame_controles, text="🗑️ Limpar", width=65, fg_color="#362233", hover_color="#4F304A", font=("Segoe UI", 13, "bold"), corner_radius=8, height=32, command=limpar_memoria_gui)
btn_limpar.pack(side="left", expand=True, fill="x", padx=5)

btn_mic = ctk.CTkButton(frame_controles, text="🎙️ Mic On", width=65, fg_color="#2E4A35", hover_color="#3A5E44", font=("Segoe UI", 13, "bold"), corner_radius=8, height=32, command=alternar_mic)
btn_mic.pack(side="left", expand=True, fill="x", padx=5)

btn_som = ctk.CTkButton(frame_controles, text="🔊     Som On", width=65, fg_color="#2E4A35", hover_color="#3A5E44", font=("Segoe UI", 13, "bold"), corner_radius=8, height=32, command=alternar_som)
btn_som.pack(side="left", expand=True, fill="x", padx=5)

# ------------------------------------------
#  COLUNA 3: Debug Mode (DIREITO)
# ------------------------------------------

# --- OUTER FRAME (CRIA UM BLOCO SÓLIDO ROXO) ---
frame_debug_outer = ctk.CTkFrame(app, fg_color=COR_ROXO, corner_radius=0)
frame_debug_outer.grid(row=0, column=2, padx=25, pady=35, sticky="nsew")

# --- INNER FRAME (PAINEL DE CONTEÚDO) ---
frame_debug = ctk.CTkFrame(frame_debug_outer, fg_color=COR_BG_PAINEL, corner_radius=0)
frame_debug.pack(fill="both", expand=True, padx=2, pady=2)

img_hdr_dir = criar_gradiente((255,106,0), (138,43,226), 600, 45) # Usa a função para criar gradientes
app.grad_dir = ctk.CTkImage(light_image=img_hdr_dir, dark_image=img_hdr_dir, size=(600, 45))
hdr_dir = ctk.CTkLabel(frame_debug, image=app.grad_dir, text="⚙ Debug Mode", compound="center", font=("Segoe UI", 15, "bold"), text_color="white")
hdr_dir.pack(fill="x", padx=0, pady=0)

scroll_debug = ctk.CTkScrollableFrame(frame_debug, fg_color="transparent")
scroll_debug.pack(fill="both", expand=True, padx=10, pady=10)

frame_stats = ctk.CTkFrame(frame_debug, fg_color="transparent")
frame_stats.pack(fill="x", padx=15, pady=15)
frame_stats.grid_columnconfigure((0, 1, 2), weight=1, uniform="box")

# --- FUNÇÃO QUE AUXILIA NA ADIÇÃO DE UM DEBUG CHAT ---
def criar_box_stat(parent, titulo, cor_fundo, cor_texto, coluna):
    f = ctk.CTkFrame(parent, fg_color=cor_fundo, border_color=cor_texto, border_width=2, corner_radius=5)
    f.grid(row=0, column=coluna, sticky="nsew", padx=5)
    
    ctk.CTkLabel(f, text=titulo, font=("Segoe UI", 11, "bold"), text_color=cor_texto).pack(pady=(8,0))
    lbl_val = ctk.CTkLabel(f, text="0", font=("Segoe UI", 18, "bold"), text_color="white")
    lbl_val.pack(pady=(0,8))
    return lbl_val

lbl_cpu = criar_box_stat(frame_stats, "CPU", "#183D26", "#2ECC71", 0)   
lbl_ram = criar_box_stat(frame_stats, "RAM", "#15253A", "#3498DB", 1)   
lbl_ping = criar_box_stat(frame_stats, "PING", "#331526", "#FF69B4", 2)

# --- FUNÇÃO QUE MONITORA OS RECURSOS DA MÁQUINA ---
def loop_hardware():
    while True:
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().used / (1024**3)
        
        app.after(0, lambda c=cpu, r=ram, p=latencia_ms: [
            lbl_cpu.configure(text=f"{c}%"),
            lbl_ram.configure(text=f"{r:.1f}GB"),
            lbl_ping.configure(text=f"{p} ms")
        ])
        
        time.sleep(2)

# ==========================================
# 4. Funções de Inserção Visual
# ==========================================

# --- FUNÇÃO QUE ATUALIZA O STATUS CENTRAL ---
def atualizar_status(texto, cor):
    app.after(0, lambda: lbl_status.configure(text=texto, text_color=cor))

# --- FUNÇÃO QUE ADICIONA UM BALAO DE CHAT ---
def adicionar_balao_chat(texto, is_user=False):
    
    def _inserir():
        frame_msg = ctk.CTkFrame(scroll_chat, fg_color="transparent")
        frame_msg.pack(fill="x", pady=5)
        
        cor_fundo = COR_ROXO if is_user else "#FF6A00"
        alinhamento = "e" if is_user else "w"
        nome = "👤 Eu" if is_user else "👧🏻 R.I.O."
        
        balao = ctk.CTkFrame(frame_msg, fg_color=cor_fundo, corner_radius=10)
        balao.pack(anchor=alinhamento, padx=5)
        
        ctk.CTkLabel(balao, text=nome, font=("Segoe UI", 10, "bold"), text_color="#F0F0F0").pack(anchor=alinhamento, padx=10, pady=(5,0))
        ctk.CTkLabel(balao, text=texto, font=("Segoe UI", 14), text_color="white", wraplength=250, justify="left").pack(padx=15, pady=(0, 10))
        
        app.update_idletasks() # Força a interface a calcular o novo tamanho
        scroll_chat._parent_canvas.yview_moveto(1.0)
        
    app.after(0, _inserir)

# --- FUNÇÃO QUE ESCREVE NO LOG ---
def log_debug(texto, nivel="INFO"):
    print(f"[{nivel}] {texto}")
    cores = {"SUCCESS": "#2ECC71", "INFO": "#3498DB", "WARNING": "#F1C40F", "ERROR": "#FF3333"}
    cor_borda = cores.get(nivel, "white")
    
    def _inserir():
        card = ctk.CTkFrame(scroll_debug, fg_color="#20202D", border_width=1, border_color=cor_borda, corner_radius=5)
        card.pack(fill="x", pady=4, padx=2)
        hora = time.strftime("%H:%M:%S")
        
        ctk.CTkLabel(card, text=f"[{hora}] {nivel}", font=("Segoe UI", 10, "bold"), text_color=cor_borda).pack(anchor="w", padx=10, pady=(5,0))
        ctk.CTkLabel(card, text=texto, font=("Segoe UI", 11), text_color="#D3D3D3", wraplength=280, justify="left").pack(anchor="w", padx=10, pady=(0,5))
        scroll_debug._parent_canvas.yview_moveto(1.0)
    app.after(0, _inserir)

# --- FUNÇÃO QUE SE COMUNICA COM A RIO ---
def comunicar(texto_print, modo, texto_fala=None):
    global is_animating_waves, som_ativado
    adicionar_balao_chat(texto_print, is_user=False)
    
    if modo == "fala" and som_ativado:
        fala = texto_fala if texto_fala else texto_print
        is_animating_waves = True 
        try:
            engine.say(fala)
            engine.runAndWait() 
        finally:
            is_animating_waves = False 

# ==========================================
# 5. Back-end da Assistente
# ==========================================

# --- FUNÇÃO QUE OUVE PASSIVAMENTE PELA API DO GOOGLE ---
def escutar_wake_word():
    global ativar_voz_manual
    
    if ativar_voz_manual:
        ativar_voz_manual = False 
        return True
    
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        
        try:
            audio = recognizer.listen(source, timeout=2, phrase_time_limit=3)
            texto = recognizer.recognize_google(audio, language='pt-BR').lower()
            log_debug(f"[AUDIO DETECTADO]: '{texto}'", "INFO")
            
            gatilhos = ["rio", "riu", "fio", "tio", "e o", "ligar", "acordar", "iniciar", "ouvir"]
            
            if any(palavra in texto for palavra in gatilhos):
                atualizar_status("⚡ OUVINDO...", "#FF7F50")
                return True
        except: pass
    return False

# --- FUNÇÃO QUE ESCUTA O COMANDO PRINCIPAL APÓS ATIVAÇÃO ---
def ouvir_comando():
    global is_animating_waves
    recognizer = sr.Recognizer()
    
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        try:
            is_animating_waves = True 
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=15)
            is_animating_waves = False 
            
            texto = recognizer.recognize_google(audio, language='pt-BR')
            adicionar_balao_chat(texto, is_user=True)
            return texto.lower()
        except:
            is_animating_waves = False
            log_debug("[RUÍDO NÃO COMPREENDIDO]", "WARNING")
            return ""
   
# --- FUNÇÃO QUE EXECUTA UM JSON ---          
def executar_acao_json(dados_json, modo):
    acao = dados_json.get("acao")
    alvo = dados_json.get("alvo", "vazio") # Se não vier alvo, define como "vazio"
    
    log_debug(f"[AÇÃO]: {acao} | {alvo}", "WARNING")

    if acao == "abrir_site":
        if alvo == "google" or alvo == "vazio":
            comunicar("Abrindo o Google.", modo)
            webbrowser.open("https://www.google.com")
        elif alvo == "youtube":
            comunicar("Abrindo o YouTube.", modo)
            webbrowser.open("https://www.youtube.com")
            
    elif acao == "abrir_pasta":
        comunicar("Abrindo sua pasta de documentos.", modo)
        os.startfile(r"C:\Documentos") 
        
    elif acao == "pesquisar_google":
        if alvo != "vazio":
            comunicar(f"Pesquisando por {alvo} no Google.", modo)
            webbrowser.open(f"https://www.google.com/search?q={alvo}")
        else:
            comunicar("O que você gostaria de buscar no Google?", modo)
            
    elif acao == "pesquisar_video":
        if alvo != "vazio":
            comunicar(f"Pesquisando por {alvo} no YouTube.", modo)
            webbrowser.open(f"https://www.youtube.com/results?search_query={alvo}")
        else:
            comunicar("O que exatamente você quer que eu pesquise?", modo)


# --- FUNÇÃO QUE PROCESSA COMANDOS PRINCIPAIS ---
def processar_comando(comando, modo):
    global memoria_conversa, latencia_ms
    
    comando = comando.lower()
    
    atualizar_status("🧠 PENSANDO...", "#2ECC71")

    palavras_de_comando = ["abrir", "abra", "pesquisar", "pesquise", "busque", "buscar"]
    
    # ==========================================
    # CÉREBRO 2: ROTA DE COMANDOS DE SISTEMA
    # ==========================================
    
    if any(palavra in comando for palavra in palavras_de_comando):
        log_debug("[ROTEADOR DO CEREBRO 02 ATIVADO]", "INFO")
        
        contexto_isolado = [
            {"role": "system", "content": """Você é um extrator de comandos. Retorne APENAS um JSON válido.
             
             Ações permitidas: "abrir_site", "abrir_pasta", "pesquisar_video", "pesquisar_google".

                EXEMPLOS ESTRITOS:
                 Usuário: "abrir o google" -> {"acao": "abrir_site", "alvo": "google"}
                 Usuário: "abrir documentos" -> {"acao": "abrir_pasta", "alvo": "documentos"}
                 Usuário: "pesquise sobre java no youtube" -> {"acao": "pesquisar_video", "alvo": "java"}
                 Usuário: "pesquisar receitas" -> {"acao": "pesquisar_google", "alvo": "receitas"}
                 Usuário: "busque o que é python" -> {"acao": "pesquisar_google", "alvo": "o que é python"}"""},   
            
            {"role": "user", "content": comando}
        ]
        
        try:
            inicio_tempo = time.time()
            
            with trava_llm:
                response = client.chat.completions.create(
                    model="gemma-3-1b",
                    messages=contexto_isolado,
                    temperature=0.0 
                )
                
            latencia_ms = int((time.time() - inicio_tempo) * 1000)
            resposta_json = response.choices[0].message.content
            match_json = re.search(r'\{.*?\}', resposta_json, re.DOTALL)
            
            if match_json:
                log_debug(f"[JSON EXTRAÍDO COM SUCESSO]", "SUCCESS")
                executar_acao_json(json.loads(match_json.group(0)), modo)
                atualizar_status("⚡ PRONTO", "#A9A9A9")
                return 
                
        except Exception as e: 
            log_debug(f"[FALHA DO ROTEADOR NO CEREBRO 02]: {e}", "ERROR")
            atualizar_status("⚡ PRONTO", "#A9A9A9")
            return

    # ==========================================
    # CÉREBRO 1: ROTA DE CONVERSA NORMAL
    # ==========================================
    
    log_debug("[INFERÊNCIA DO CEREBRO 01 INICIADA]", "INFO")
    
    if "limpar memória" in comando or "reset" in comando:
        limpar_memoria_gui()
        atualizar_status("⚡ PRONTO", "#A9A9A9")
        return

    memoria_conversa.append({"role": "user", "content": comando})
    
    try:
        inicio_tempo = time.time()
        
        with trava_llm:
            response = client.chat.completions.create(
                model="gemma-3-1b",
                messages=memoria_conversa,
                temperature=0.4,     
            )
        
        latencia_ms = int((time.time() - inicio_tempo) * 1000)
        resposta_rio = response.choices[0].message.content
        memoria_conversa.append({"role": "assistant", "content": resposta_rio})
        
        # 1. Limpa markdown indesejado
        fala_limpa_print = resposta_rio.replace("*", "").replace("`", "")
        
        # 2. Cria versão para a VOZ 
        fala_limpa_voz = re.sub(r'[:;=xX][\-\^]?[3DpPoO0\(\)\[\]\\/|]', '', fala_limpa_print)
        fala_limpa_voz = re.sub(r'\([oO0]\.[oO0]\)', '', fala_limpa_voz) 
        fala_limpa_voz = re.sub(r'[^a-zA-Z0-9\s.,!?áéíóúãõâêîôûçÁÉÍÓÚÃÕÂÊÎÔÛÇ]', '', fala_limpa_voz)
        
        log_debug(f"[RESPOSTA GERADA] {fala_limpa_print}")
        comunicar(fala_limpa_print, modo, texto_fala=fala_limpa_voz)

        if len(memoria_conversa) > 11: 
            memoria_conversa = [memoria_conversa[0]] + memoria_conversa[-10:]
            
    except Exception as e:
        log_debug(f"[FALHA NA INFERÊNCIA DO CEREBRO 01]: {e}", "ERROR")
        comunicar("Mó paia, deu erro na minha cabeça :(", modo)
    
    atualizar_status("⚡ PRONTO", "#A9A9A9")

# ==========================================
# 6. Loop de Escuta Passiva
# ==========================================

# --- FUNÇÃO QUE CRIA UM LOOP NO ASSISTENTE ---
def loop_da_assistente():
    global cancelar_voz
    
    log_debug("[SISTEMA INICIADO COM SUCESSO]", "SUCCESS")
    log_debug("[AGUARDANDO COMANDOS]", "INFO")
    
    while True:
        if escutar_wake_word():
            cancelar_voz = False 
            comunicar("Pode falar :3", "fala")
            
            while True:
                if cancelar_voz:
                    log_debug("[VOZ OVERRIDE TEXTO]", "WARNING")
                    atualizar_status("⚡ PRONTO", "#A9A9A9")
                    break 
                
                comando = ouvir_comando()
                
                if cancelar_voz:
                    log_debug("[VOZ OVERRIDE TEXTO]", "WARNING")
                    atualizar_status("⚡ PRONTO", "#A9A9A9")
                    break
                    
                if not comando: 
                    atualizar_status("⚡ PRONTO", "#A9A9A9")
                    break 
                
                palavras_despedida = ["obrigado", "adeus", "tchau", "valeu", "dormir"]
                
                if any(p in comando for p in palavras_despedida) and "rio" in comando:
                    comunicar("Flw! Fui de arrasta pra cima! :P", "fala")
                    atualizar_status("⚡ PRONTO", "#A9A9A9")
                    break 
                elif "desligar assistente" in comando:
                    comunicar("Desligando sistemas de vez! Adeus! (O-O)", "fala")
                    os._exit(0)
                else:
                    processar_comando(comando, "fala")
                    break 

if __name__ == "__main__":
    animar_ondas()
    threading.Thread(target=loop_da_assistente, daemon=True).start()
    threading.Thread(target=loop_hardware, daemon=True).start()
    app.mainloop()
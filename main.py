from fastapi import FastAPI, Form, File, UploadFile, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer, CircleModuleDrawer, SquareModuleDrawer
from qrcode.image.styles.colormasks import SolidFillColorMask
import io
from PIL import Image, ImageColor

app = FastAPI(title="Micro-SaaS: QR Studio Pro")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# MOTOR CENTRAL (A Lógica Abstraída)
# ==========================================
async def processar_qr_code(dados_texto: str, tamanho: int, borda: int, cor_frente: str, cor_fundo: str, estilo: str, logo: UploadFile):
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_H,
        box_size=tamanho,
        border=borda,
    )
    qr.add_data(dados_texto) # Usa o texto final (URL ou Wi-Fi)
    qr.make(fit=True)
    
    if estilo == "bolinha":
        drawer = CircleModuleDrawer()
    elif estilo == "arredondado":
        drawer = RoundedModuleDrawer(radius_ratio=1)
    else:
        drawer = SquareModuleDrawer()

    try:
        rgb_frente = ImageColor.getrgb(cor_frente)
        rgb_fundo = ImageColor.getrgb(cor_fundo)
    except ValueError:
        raise HTTPException(status_code=400, detail="Cor inválida. Use Hex (ex: #FF0000).")

    color_mask = SolidFillColorMask(front_color=rgb_frente, back_color=rgb_fundo)

    img_qr = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=drawer,
        color_mask=color_mask
    ).convert('RGBA')
    
    if logo:
        if logo.content_type not in ["image/jpeg", "image/png"]:
            raise HTTPException(status_code=400, detail="O logo deve ser PNG ou JPG.")
        try:
            logo_bytes = await logo.read()
            logo_img = Image.open(io.BytesIO(logo_bytes))
            
            if logo_img.mode != 'RGBA':
                logo_img = logo_img.convert('RGBA')

            width_qr, height_qr = img_qr.size
            logo_max_size = int(width_qr * 0.25)
            logo_img.thumbnail((logo_max_size, logo_max_size), Image.Resampling.LANCZOS)
            
            margem_logo = 20 
            box_size = logo_max_size + margem_logo
            caixa_fundo = Image.new('RGBA', (box_size, box_size), rgb_fundo)
            
            pos_x_box = (width_qr - box_size) // 2
            pos_y_box = (height_qr - box_size) // 2
            img_qr.paste(caixa_fundo, (pos_x_box, pos_y_box))

            width_logo, height_logo = logo_img.size
            pos_x = (width_qr - width_logo) // 2
            pos_y = (height_qr - height_logo) // 2
            img_qr.paste(logo_img, (pos_x, pos_y), mask=logo_img)
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Erro ao processar o logo: {str(e)}")

    buf = io.BytesIO()
    img_qr.convert('RGB').save(buf, format="PNG")
    buf.seek(0)
    
    return buf

# ==========================================
# ENDPOINT 1: Geração de URL
# ==========================================
@app.post("/gerar/")
async def gerar_qrcode_pro(
    url: str = Form(..., description="A URL ou texto"),
    tamanho: int = Form(10),
    borda: int = Form(4),
    cor_frente: str = Form("#000000"),
    cor_fundo: str = Form("#FFFFFF"),
    estilo: str = Form("bolinha"),
    logo: UploadFile = File(None)
):
    buf = await processar_qr_code(url, tamanho, borda, cor_frente, cor_fundo, estilo, logo)
    return StreamingResponse(buf, media_type="image/png")

# ==========================================
# ENDPOINT 2: Geração de Wi-Fi
# ==========================================
@app.post("/gerar/wifi/")
async def gerar_qrcode_wifi(
    ssid: str = Form(..., description="Nome da Rede Wi-Fi"),
    password: str = Form("", description="Senha da Rede"),
    criptografia: str = Form("WPA", description="WPA, WEP ou nopass"),
    oculta: str = Form("false", description="Rede oculta? true ou false"),
    # Parâmetros de estilo herdados
    tamanho: int = Form(10),
    borda: int = Form(4),
    cor_frente: str = Form("#000000"),
    cor_fundo: str = Form("#FFFFFF"),
    estilo: str = Form("bolinha"),
    logo: UploadFile = File(None)
):
    # Formata a string no padrão universal de Wi-Fi
    hidden_flag = "true" if oculta.lower() == "true" else "false"
    wifi_string = f"WIFI:T:{criptografia};S:{ssid};P:{password};H:{hidden_flag};;"
    
    # Repassa a string gerada para o nosso motor central
    buf = await processar_qr_code(wifi_string, tamanho, borda, cor_frente, cor_fundo, estilo, logo)
    return StreamingResponse(buf, media_type="image/png")
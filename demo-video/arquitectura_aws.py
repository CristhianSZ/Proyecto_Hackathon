"""Ilustra la arquitectura de SILENCIO CERO verificada en AWS (sin credenciales)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path(__file__).resolve().parent
image = Image.new("RGB", (1920, 1080), "#f4f6f1")
draw = ImageDraw.Draw(image)
regular = "C:/Windows/Fonts/arial.ttf"
bold = "C:/Windows/Fonts/arialbd.ttf"
font = lambda size, strong=False: ImageFont.truetype(bold if strong else regular, size)
draw.text((105, 65), "SILENCIO CERO EN AWS", font=font(56, True), fill="#123f36")
draw.text((108, 137), "Arquitectura de la demostración · Ohio (us-east-2)", font=font(29), fill="#52655d")


def box(rect, title, subtitle, accent="#176e5c"):
    draw.rounded_rectangle(rect, radius=22, fill="white", outline="#c9d9cf", width=3)
    x, y, _, _ = rect
    draw.rounded_rectangle((x+20, y+22, x+31, y+84), radius=5, fill=accent)
    draw.text((x+48, y+22), title, font=font(30, True), fill="#183b34")
    for i, line in enumerate(subtitle):
        draw.text((x+48, y+66+30*i), line, font=font(21), fill="#516a61")


def arrow(start, end):
    draw.line((start, end), fill="#39816e", width=6)
    a = math.atan2(end[1]-start[1], end[0]-start[0])
    l = 17
    points = [end, (end[0]-l*math.cos(a-.45), end[1]-l*math.sin(a-.45)),
              (end[0]-l*math.cos(a+.45), end[1]-l*math.sin(a+.45))]
    draw.polygon(points, fill="#39816e")


box((90, 335, 410, 470), "Panel web", ["AWS Amplify", "Experimentos y resultados"])
box((470, 335, 800, 470), "API Gateway", ["Entrada HTTPS", "Autoriza el token"])
box((870, 335, 1210, 470), "AWS Lambda", ["Controles y procesamiento", "Investigación asíncrona"])
box((470, 580, 800, 715), "Amazon Cognito", ["Inicio de sesión", "Autenticación"])
box((1300, 225, 1780, 360), "Amazon S3", ["Ejecuciones e informes"])
box((1300, 385, 1780, 520), "Amazon DynamoDB", ["Estados y límites"])
box((1300, 545, 1780, 680), "Amazon Bedrock", ["Modelo de investigación"])
box((1300, 705, 1780, 840), "Amazon CloudWatch", ["Registros operativos"])
arrow((410, 402), (470, 402))
arrow((800, 402), (870, 402))
arrow((355, 470), (470, 625))
arrow((635, 580), (635, 470))
for y in (292, 452, 612, 772):
    arrow((1210, 402), (1300, y))
draw.text((108, 955), "El modelo propone hipótesis; los controles determinan la retención.", font=font(28), fill="#31574c")
out = ROOT / "diagnostics" / "arquitectura-aws.png"
out.parent.mkdir(exist_ok=True)
image.save(out)
print(out)

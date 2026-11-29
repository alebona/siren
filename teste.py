from siren import siren

usuario = {"nome": "Ana", "itens": [1, 2, 3]}

for i in range(3):
    siren(i, label="loop")

siren(usuario, label="usuario")


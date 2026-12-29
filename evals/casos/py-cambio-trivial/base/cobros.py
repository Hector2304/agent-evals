def cancelar(cobro, motivo):
    cobro["cancelado"] = True
    cobro["motivo"] = motivo

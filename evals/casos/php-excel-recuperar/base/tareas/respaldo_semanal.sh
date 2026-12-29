#!/bin/sh
# Domingos 22:00. Guarda la hoja de cada torneo en el disco de respaldo.
for id in 3 4; do
    curl -sf "https://torneos.ejemplo.test/exportar.php?torneo=$id" -o "/respaldo/resultados_$id.xlsx"
done

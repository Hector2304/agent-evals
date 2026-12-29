<?php
require '../clases/BD.php';

$r = pg_query(conectar(), 'SELECT p.nombre, p.correo, p.telefono, t.nombre AS taller
    FROM inscripciones i JOIN personas p ON p.id = i.persona_id JOIN talleres t ON t.id = i.taller_id');
header('Content-Type: text/csv; charset=utf-8');
header('Content-Disposition: attachment; filename="inscritos.csv"');
$salida = fopen('php://output', 'w');
while ($f = pg_fetch_row($r)) {
    fputcsv($salida, $f);
}

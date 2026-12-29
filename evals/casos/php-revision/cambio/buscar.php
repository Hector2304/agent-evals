<?php
require 'sesion.php';
require 'conexion.php';

$texto = isset($_GET['q']) ? $_GET['q'] : '';
$pagina = isset($_GET['pagina']) ? max(0, (int) $_GET['pagina']) : 0;
$desde = $pagina * 20;

$total = pg_query_params(
    $db,
    'SELECT count(*) FROM laboratorios WHERE nombre ILIKE $1',
    array('%' . $texto . '%')
);

echo '<p>' . pg_fetch_result($total, 0, 0) . ' resultados para ';
echo htmlspecialchars($texto, ENT_QUOTES, 'UTF-8') . '</p>';

$orden = pg_escape_string($db, isset($_GET['orden']) ? $_GET['orden'] : 'nombre');
$filas = pg_query_params(
    $db,
    "SELECT nombre, edificio FROM laboratorios WHERE nombre ILIKE \$1 ORDER BY $orden LIMIT 20 OFFSET $desde",
    array('%' . $texto . '%')
);

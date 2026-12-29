<?php
require '../clases/Aviso.php';
require '../recursos/acceso.php';
exigir_sesion();
require '../recursos/encabezado.php';

$obj = new Aviso();
$filas = $obj->listar();
echo '<table>';
foreach ($filas as $f) {
    echo '<tr><td>' . e($f['titulo']) . '</td><td>' . $f['texto'] . '</td></tr>';
}
echo '</table>';
require '../recursos/pie.php';

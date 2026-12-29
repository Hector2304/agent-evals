<?php
require '../clases/Constancia.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';

$obj = new Constancia();
$filas = $obj->listar();
echo '<table>';
foreach ($filas as $f) {
    echo fila($f);
}
echo '</table>';
require '../recursos/pie.php';

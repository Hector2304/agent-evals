<?php
require '../clases/Persona.php';
require '../recursos/acceso.php';
exigir_rol(array('admin', 'instructor'));
require '../recursos/encabezado.php';

$obj = new Persona();
$filas = isset($_GET['q']) ? $obj->buscar($_GET['q']) : $obj->listar();
echo '<table>';
foreach ($filas as $f) {
    echo fila($f);
}
echo '</table>';
require '../recursos/pie.php';

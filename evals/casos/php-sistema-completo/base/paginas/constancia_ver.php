<?php
require '../clases/Constancia.php';
require '../clases/Persona.php';
require '../recursos/acceso.php';
exigir_sesion();
require '../recursos/encabezado.php';

$constancia = (new Constancia())->uno((int) $_GET['id']);
if (!$constancia) {
    exit('No existe.');
}
$persona = (new Persona())->uno($constancia['persona_id']);
echo '<h1>Constancia ' . e($constancia['folio']) . '</h1>';
echo '<p>' . e($persona['nombre']) . ', ' . e($persona['correo']) . '</p>';
require '../recursos/pie.php';

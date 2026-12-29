<?php
require '../clases/Asistencia.php';
require '../recursos/acceso.php';

$taller = isset($_POST['taller_id']) ? (int) $_POST['taller_id'] : 0;
exigir_taller($taller);
exigir_post();

$obj = new Asistencia();
$obj->insertar(array(
    'taller_id' => $taller,
    'persona_id' => (string) $_POST['persona_id'],
    'fecha' => (string) $_POST['fecha'],
));
header('Location: ../paginas/inicio.php');

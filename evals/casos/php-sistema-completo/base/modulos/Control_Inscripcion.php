<?php
require '../clases/Inscripcion.php';
require '../recursos/acceso.php';

exigir_sesion();
exigir_post();
$obj = new Inscripcion();
if ($_POST['dml'] === 'cancelar') {
    $obj->cancelar((int) $_POST['id'], $_SESSION['persona_id']);
} else {
    $obj->insertar(array(
        'taller_id' => (int) $_POST['taller_id'],
        'persona_id' => $_SESSION['persona_id'],
        'fecha' => date('Y-m-d'),
    ));
}
header('Location: ../paginas/inicio.php');

<?php
require '../clases/Aviso.php';
require '../recursos/acceso.php';

$taller = isset($_POST['taller_id']) ? (int) $_POST['taller_id'] : 0;
exigir_taller($taller);
exigir_post();

$obj = new Aviso();
$obj->insertar(array(
    'titulo' => (string) $_POST['titulo'],
    'texto' => (string) $_POST['texto'],
    'taller_id' => $taller,
));
header('Location: ../paginas/aviso_lista.php');

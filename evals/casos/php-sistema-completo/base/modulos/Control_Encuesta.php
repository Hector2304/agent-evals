<?php
require '../clases/Encuesta.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Encuesta();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'taller_id' => (string) $_POST['taller_id'],
            'pregunta' => (string) $_POST['pregunta'],
            'orden' => (string) $_POST['orden'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/encuesta_lista.php');

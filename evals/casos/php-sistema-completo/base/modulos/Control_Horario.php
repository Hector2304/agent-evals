<?php
require '../clases/Horario.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Horario();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'taller_id' => (string) $_POST['taller_id'],
            'dia' => (string) $_POST['dia'],
            'hora' => (string) $_POST['hora'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/horario_lista.php');

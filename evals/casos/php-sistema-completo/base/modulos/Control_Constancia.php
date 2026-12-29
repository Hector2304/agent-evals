<?php
require '../clases/Constancia.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Constancia();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'persona_id' => (string) $_POST['persona_id'],
            'taller_id' => (string) $_POST['taller_id'],
            'folio' => (string) $_POST['folio'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/constancia_lista.php');

<?php
require '../clases/Prestamo.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Prestamo();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'material_id' => (string) $_POST['material_id'],
            'persona_id' => (string) $_POST['persona_id'],
            'fecha' => (string) $_POST['fecha'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/prestamo_lista.php');

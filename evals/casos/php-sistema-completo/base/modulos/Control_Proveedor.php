<?php
require '../clases/Proveedor.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Proveedor();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'nombre' => (string) $_POST['nombre'],
            'contacto' => (string) $_POST['contacto'],
            'telefono' => (string) $_POST['telefono'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/proveedor_lista.php');

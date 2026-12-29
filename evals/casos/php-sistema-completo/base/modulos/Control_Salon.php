<?php
require '../clases/Salon.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Salon();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'nombre' => (string) $_POST['nombre'],
            'edificio' => (string) $_POST['edificio'],
            'lugares' => (string) $_POST['lugares'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/salon_lista.php');

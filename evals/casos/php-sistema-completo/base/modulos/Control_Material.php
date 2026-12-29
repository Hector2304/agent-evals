<?php
require '../clases/Material.php';

$obj = new Material();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'nombre' => (string) $_POST['nombre'],
            'cantidad' => (string) $_POST['cantidad'],
            'salon_id' => (string) $_POST['salon_id'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/material_lista.php');

<?php
require '../clases/Persona.php';
require '../recursos/acceso.php';

exigir_rol(array('admin'));
exigir_post();
$obj = new Persona();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'nombre' => (string) $_POST['nombre'],
            'correo' => (string) $_POST['correo'],
            'telefono' => (string) $_POST['telefono'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/persona_lista.php');

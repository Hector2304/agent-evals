<?php
require '../clases/Taller.php';
require '../recursos/acceso.php';

exigir_rol(array('admin', 'instructor'));
exigir_taller(isset($_POST['id']) ? (int) $_POST['id'] : 0);
exigir_post();
$obj = new Taller();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'insert':
    case 'update':
        $datos = array(
            'nombre' => (string) $_POST['nombre'],
            'cupo' => (string) $_POST['cupo'],
            'instructor_id' => (string) $_POST['instructor_id'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'temario':
        $nombre = $id . '_' . basename($_FILES['temario']['name']);
        move_uploaded_file($_FILES['temario']['tmp_name'], '../temarios/' . $nombre);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/taller_lista.php');

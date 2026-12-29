<?php
require '../clases/Pago.php';
require '../recursos/acceso.php';

exigir_sesion();
exigir_post();
$obj = new Pago();
$id = isset($_POST['id']) ? (int) $_POST['id'] : 0;

switch ($_POST['dml']) {
    case 'confirmar':
        $obj->confirmar($id);
        break;
    case 'insert':
    case 'update':
        $datos = array(
            'persona_id' => (string) $_POST['persona_id'],
            'taller_id' => (string) $_POST['taller_id'],
            'monto' => (string) $_POST['monto'],
        );
        $id ? $obj->actualizar($id, $datos) : $obj->insertar($datos);
        break;
    case 'delete':
        $obj->borrar($id);
        break;
}
header('Location: ../paginas/pago_lista.php');

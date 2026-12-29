<?php
class Torneos
{
    public static function todos()
    {
        return json_decode(file_get_contents(__DIR__ . '/../datos/torneos.json'), true);
    }

    public static function buscar($id)
    {
        foreach (self::todos() as $t) {
            if ($t['id'] === $id) {
                return $t;
            }
        }
        return null;
    }
}

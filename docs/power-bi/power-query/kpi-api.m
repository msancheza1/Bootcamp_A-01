let
    Fuente = CarsystemLeer("kpis"),
    AbrirValor = (Indicador as text, Periodo as text, Dato as any, Meta as any) as list =>
        let
            Detalle = if Value.Is(Dato, type record) then Table.ToRecords(Record.ToTable(Dato))
                      else {[Name = null, Value = Dato]}
        in List.Transform(Detalle, each [
            Indicador = Indicador, Periodo = Periodo, Desglose = _[Name],
            Valor = if Value.Is(_[Value], type number) then _[Value] else null,
            Meta = if Meta = null then null else Text.From(Meta, "es-CO")]),
    Registros = List.Combine(List.Transform(Fuente, each List.Combine({
        AbrirValor(_[indicador], "Línea base", _[linea_base], _[meta]),
        AbrirValor(_[indicador], "Actual", _[actual], _[meta])
    }))),
    Tipos = Table.TransformColumnTypes(Table.FromRecords(Registros, {"Indicador","Periodo","Desglose","Valor","Meta"}),
                                      {{"Indicador", type text}, {"Periodo", type text}, {"Desglose", type text},
                                       {"Valor", type number}, {"Meta", type text}})
in Tipos

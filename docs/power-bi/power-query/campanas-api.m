let
    Fuente = CarsystemLeer("campaigns"),
    Campos = {"campana_id","nombre","canal","fecha_inicio","fecha_fin","inversion_cop","valor_ventas_con_origen_cop",
              "roas_historico","escenario_inversion_reducida_cop","escenario_roas_ingresos_constantes","meta_roas","alerta","actual"},
    Tabla = Table.FromRecords(List.Transform(Fuente, each Record.SelectFields(_, Campos, MissingField.UseNull)), Campos),
    ActualNoNulo = Table.TransformColumns(Tabla, {{"actual", each if _ is record then _ else
        [cotizaciones=null, ventas=null, ingresos_cop=null]}}),
    Actual = Table.ExpandRecordColumn(ActualNoNulo, "actual", {"cotizaciones","ventas","ingresos_cop"},
        {"mvp_cotizaciones","mvp_ventas","mvp_ingresos_cop"}),
    Tipos = Table.TransformColumnTypes(Actual, {{"fecha_inicio",type date},{"fecha_fin",type date},
       {"inversion_cop",Currency.Type},{"valor_ventas_con_origen_cop",Currency.Type},{"mvp_ingresos_cop",Currency.Type},
       {"mvp_cotizaciones",Int64.Type},{"mvp_ventas",Int64.Type},{"escenario_inversion_reducida_cop",Currency.Type},
       {"roas_historico",type number},{"escenario_roas_ingresos_constantes",type number},{"meta_roas",type number},
       {"alerta",type logical}}, "en-US")
in Tipos

// Crea parámetros CarsystemEntorno, CarsystemUrlAWS y CarsystemAnalyticsKey.
// Guarda esta función como CarsystemLeer. Para la fuente Web selecciona Anónimo.
(recurso as text) as list =>
let
    Entorno = Text.Lower(Text.Trim(CarsystemEntorno)),
    Url = if Entorno = "local" then "http://127.0.0.1:8000/"
          else if Entorno = "aws" and Text.StartsWith(CarsystemUrlAWS, "https://")
          then CarsystemUrlAWS
          else error "Selecciona local o configura una URL AWS HTTPS.",
    Clave = Text.Trim(CarsystemAnalyticsKey),
    Salida = if Clave = "" then error "Configura la clave analítica del entorno."
             else Json.Document(Web.Contents(Url, [
                 RelativePath = "api/reports/" & recurso,
                 Headers = [#"X-Analytics-Key" = Clave],
                 Timeout = #duration(0, 0, 0, 20)
             ]))
in Salida

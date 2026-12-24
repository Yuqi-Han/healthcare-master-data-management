let
    Load = (name as text) as table =>
        let
            Source = Csv.Document(Web.Contents("https://yuqi-han.github.io/healthcare-master-data-management/",[RelativePath=name & ".csv"]),[Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]),
            Data = Table.PromoteHeaders(Source,[PromoteAllScalars=true])
        in Data,
    Scorecard = Table.TransformColumnTypes(Load("bi"),{{"records",Int64.Type},{"cases",Int64.Type},{"breaches",Int64.Type},{"closed",Int64.Type},{"before_distinct",Int64.Type},{"after_distinct",Int64.Type}})
in Scorecard

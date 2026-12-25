"""
Small clients for the three database servers of the tutorial.

    include("Tutorial.jl"); using .Tutorial
    use("sql", "cypher")        # only these two languages; sparql cells are skipped
    reset()                     # load the small data set into the selected servers

    sql"SELECT ..."             # DataFrame; the text is raw, so \$ needs no escaping
    sparql"SELECT ..."          # DataFrame, Bool (ASK) or Turtle text
    cypher"MATCH ..."           # DataFrame

    sql(raw"... WHERE x = \$1", [1])              with positional parameters
    sparql("..."; ds = "big")                     another dataset
    cypher(raw"... WHERE n.x = \$x"; x = 1)       with named parameters

A statement without a result table prints a short status text. Connections open on
first use. Ports and password come from PG_PORT, FUSEKI_PORT, NEO4J_HTTP_PORT, ...
"""
module Tutorial

using LibPQ, HTTP, JSON3, DataFrames, Base64
import Base: reset        # Base has a function of this name; add a method instead of hiding it

export use, reset, load_big, selected, pg, show_plan,
       sql, sparql, cypher, @sql_str, @sparql_str, @cypher_str

const ROOT = normpath(joinpath(@__DIR__, "..", ".."))
const LANGS = ["sql", "sparql", "cypher"]
const CHOSEN = Set(LANGS)
const CONN = Ref{Union{Nothing,LibPQ.Connection}}(nothing)

host() = get(ENV, "DB_HOST", "localhost")
password() = get(ENV, "TUTORIAL_PASSWORD", "tutorial-pw")
fuseki() = "http://$(host()):$(get(ENV, "FUSEKI_PORT", "3030"))"
neo4j() = "http://$(host()):$(get(ENV, "NEO4J_HTTP_PORT", "7474"))/db/neo4j/query/v2"
data(file) = joinpath(ROOT, "data", file)

"Choose the languages to run. Cells of the other languages are skipped."
function use(langs...)
    unknown = setdiff(langs, LANGS)
    isempty(unknown) || error("unknown language $unknown; choose from $LANGS")
    empty!(CHOSEN)
    union!(CHOSEN, isempty(langs) ? LANGS : langs)
    println("running: ", join(filter(in(CHOSEN), LANGS), ", "))
end

selected(lang) = lang in CHOSEN
skip(lang) = selected(lang) ? false : (println("skipped ($lang is not selected)"); true)

# --- SQL ---------------------------------------------------------------------
"The LibPQ connection."
function pg()
    if CONN[] === nothing || !isopen(CONN[])
        CONN[] = LibPQ.Connection("host=$(host()) port=$(get(ENV, "PG_PORT", "5432")) " *
                                  "dbname=tutorial user=tutor password=$(password())")
        # keep notices such as "extension already exists" out of the notebooks
        execute(CONN[], "SET client_min_messages = warning")
    end
    CONN[]
end

plain(x) = x
plain(x::LibPQ.Decimals.Decimal) = Float64(x)
plain(x::AbstractArray) = [plain(v) for v in x]

"INSERT, UPDATE and DELETE report the number of rows; CREATE and others do not."
function status(result)
    try
        "ok, rows changed: $(LibPQ.num_affected_rows(result))"
    catch e
        e isa ArgumentError || rethrow()
        "ok"
    end
end

function run_sql(query, params = nothing)
    result = params === nothing ? execute(pg(), query) : execute(pg(), query, params)
    LibPQ.num_columns(result) == 0 && return status(result)
    df = DataFrame(result)
    mapcols!(c -> identity.(plain.(c)), df)
end

# --- SPARQL ------------------------------------------------------------------
const PREFIXES = ["http://example.org/uni#" => ":", "http://example.org/jobs#" => "job:",
                  "http://www.w3.org/2000/01/rdf-schema#" => "rdfs:",
                  "http://www.w3.org/1999/02/22-rdf-syntax-ns#" => "rdf:"]

"RDF term (SPARQL JSON) -> Julia value; IRIs of the tutorial become :name."
function term(t)
    v = t.value
    if t.type == "uri"
        for (ns, p) in PREFIXES
            startswith(v, ns) && return p * v[length(ns)+1:end]
        end
        return String(v)
    end
    t.type == "bnode" && return "_:" * v
    t.type == "triple" && return "<<( $(term(v.subject)) $(term(v.predicate)) $(term(v.object)) )>>"
    dt = last(split(get(t, :datatype, ""), '#'))
    dt in ("integer", "int", "long") && return parse(Int, v)
    dt in ("decimal", "double", "float") && return parse(Float64, v)
    dt == "boolean" && return v == "true"
    haskey(t, Symbol("xml:lang")) ? "$v@$(t[Symbol("xml:lang")])" : String(v)
end

"First keyword after comments and PREFIX lines."
function verb(query)
    body = replace(query, r"<[^>\s]*>|\"[^\"]*\"" => " ", r"(?m)#.*$" => " ")
    body = replace(body, r"(?i)\bPREFIX\s+\S*:\s*" => " ")
    m = match(r"(?i)\b(SELECT|ASK|CONSTRUCT|DESCRIBE|INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|COPY|MOVE|ADD)\b", body)
    m === nothing ? "UPDATE" : uppercase(m.match)
end

function post(url, type, accept, body; headers = [])
    r = HTTP.post(url, ["Content-Type" => type, "Accept" => accept, headers...], body; status_exception = false)
    r.status < 300 || error(strip(String(r.body)))
    r.body
end

function run_sparql(query; ds = "uni")
    m = match(r"(?m)^#\s*dataset:\s*/?(\w+)", query)
    m === nothing || (ds = m[1])
    v = verb(query)
    if !(v in ("SELECT", "ASK", "CONSTRUCT", "DESCRIBE"))
        post("$(fuseki())/$ds/update", "application/sparql-update", "*/*", query)
        return "update succeeded"
    end
    url = "$(fuseki())/$ds/sparql"
    v in ("CONSTRUCT", "DESCRIBE") &&
        return strip(String(post(url, "application/sparql-query", "text/turtle", query)))
    d = JSON3.read(post(url, "application/sparql-query", "application/sparql-results+json", query))
    haskey(d, :boolean) && return d.boolean
    rows = d.results.bindings
    DataFrame([Symbol(c) => identity.([haskey(b, Symbol(c)) ? term(b[Symbol(c)]) : missing for b in rows])
               for c in d.head.vars])
end

# --- Cypher ------------------------------------------------------------------
statements(text) = filter(s -> !isempty(strip(replace(s, r"(?m)^\s*//.*$" => ""))),
                          strip.(split(text, r";[ \t]*(\n|$)")))

"JSON value of the Query API -> Julia value; a node becomes (:Label id)."
value(::Nothing) = missing
value(x) = x
value(x::AbstractString) = String(x)
value(x::JSON3.Array) = identity.([value(v) for v in x])
function value(x::JSON3.Object)
    haskey(x, :elementId) || return Dict(String(k) => value(v) for (k, v) in x)
    p = x.properties
    haskey(x, :labels) ? "(:$(join(sort(String.(x.labels)), ":")) $(get(p, :id, get(p, :name, ""))))" : "[:$(x.type)]"
end

function plan_lines(p, depth = 0, lines = String[])
    a = p.arguments
    info = haskey(p, :dbHits) ? "  rows=$(p.records) dbHits=$(p.dbHits)" :
           "  estimated rows=$(round(Int, get(a, :EstimatedRows, 0)))"
    push!(lines, "  "^depth * first(split(p.operatorType, '@')) * info * "   " * string(get(a, :Details, "")))
    foreach(c -> plan_lines(c, depth + 1, lines), p.children)
    lines
end

function run_cypher(query, params = Dict{String,Any}())
    result, changed = nothing, Dict{Symbol,Int}()
    auth = ["Authorization" => "Basic " * base64encode("neo4j:" * password())]
    for stmt in statements(query)
        body = JSON3.write(Dict("statement" => stmt, "parameters" => params, "includeCounters" => true))
        d = JSON3.read(post(neo4j(), "application/json", "application/json", body; headers = auth))
        # an error can arrive after the status line, inside a successful reply
        errors = get(d, :errors, [])
        isempty(errors) || error(errors[1].code, ": ", errors[1].message)
        plan = get(d, :profiledQueryPlan, get(d, :queryPlan, nothing))
        if plan !== nothing
            result = join(rstrip.(plan_lines(plan)), "\n")
        elseif !isempty(d.data.fields)
            result = DataFrame([Symbol(f) => identity.([value(r[i]) for r in d.data.values])
                                for (i, f) in enumerate(d.data.fields)])
        end
        for (k, v) in get(d, :counters, Dict())
            v isa Integer && !(v isa Bool) && v > 0 && (changed[k] = get(changed, k, 0) + v)
        end
    end
    result !== nothing && return result
    isempty(changed) ? "no changes" : join(["$k: $v" for (k, v) in sort(collect(changed); by = first)], ", ")
end

# --- notebook front ends --------------------------------------------------------
present(x) = x
present(x::AbstractString) = println(x)

sql(query, params = nothing) = skip("sql") ? nothing : present(run_sql(query, params))
sparql(query; ds = "uni") = skip("sparql") ? nothing : present(run_sparql(query; ds))
cypher(query; params...) =
    skip("cypher") ? nothing : present(run_cypher(query, Dict(string(k) => v for (k, v) in params)))

macro sql_str(q);    :(sql($q));    end
macro sparql_str(q); :(sparql($q)); end
macro cypher_str(q); :(cypher($q)); end

"Print a PostgreSQL plan (one text column) without truncation."
show_plan(df) = df === nothing ? nothing : foreach(println, df[!, 1])

# --- loading --------------------------------------------------------------------
function put(ds, file)
    post("$(fuseki())/$ds/update", "application/sparql-update", "*/*", "CLEAR ALL")
    HTTP.put("$(fuseki())/$ds/data?default", ["Content-Type" => "text/turtle"], read(data(file)))
end

function clear_neo4j()
    run_cypher("""MATCH (n) WHERE NOT n:BigStudent AND NOT n:BigCourse
                  CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS""")
    for kind in ("CONSTRAINT", "INDEX")          # constraints first: they own indexes
        for name in run_cypher("SHOW $kind YIELD name, type WHERE type <> 'LOOKUP' RETURN name").name
            startswith(name, "big_") || run_cypher("DROP $kind `$name` IF EXISTS")
        end
    end
end

"Restore the small data set (or, with `empty = true`, start with empty databases)."
function reset(; empty = false)
    if selected("sql")
        run_sql(empty ? "DROP SCHEMA IF EXISTS uni CASCADE; CREATE SCHEMA uni;" : read(data("uni.sql"), String))
        run_sql("SET search_path = uni, public")
    end
    selected("sparql") && (empty ? run_sparql("CLEAR ALL") : put("uni", "uni.ttl"))
    if selected("cypher")
        clear_neo4j()
        empty || run_cypher(read(data("uni.cypher"), String))
    end
    println("small data set ", empty ? "removed from: " : "loaded in: ", join(filter(selected, LANGS), ", "))
end

"Load the generated data set (about 20,000 enrollments); takes a few seconds."
function load_big()
    selected("sql") && run_sql(read(data("big.sql"), String))
    selected("sparql") && put("big", "big/big.ttl")
    if selected("cypher")
        run_cypher("MATCH (n:BigStudent|BigCourse) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS")
        for name in run_cypher("""SHOW INDEXES YIELD name, owningConstraint
                                  WHERE name STARTS WITH 'big_' AND owningConstraint IS NULL RETURN name""").name
            run_cypher("DROP INDEX `$name`")
        end
        run_cypher(read(data("big.cypher"), String))
    end
    println("big data set loaded in: ", join(filter(selected, LANGS), ", "))
end

end

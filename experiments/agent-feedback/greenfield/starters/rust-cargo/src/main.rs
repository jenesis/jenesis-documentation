use axum::{Json, Router};
use serde_json::{Value, json};

fn greeting() -> Value {
    json!({"hello": "world"})
}

#[tokio::main]
async fn main() {
    let port: u16 = std::env::var("PORT")
        .ok()
        .and_then(|port| port.parse().ok())
        .unwrap_or(8080);
    let app = Router::new().fallback(|| async { Json(greeting()) });
    let listener = tokio::net::TcpListener::bind(("127.0.0.1", port)).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn greeting_is_hello_world() {
        assert_eq!(greeting(), json!({"hello": "world"}));
    }
}

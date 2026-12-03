"""One shared Flask app. Each member registers their own blueprint here."""
import os

from flask import Flask, redirect

from routes.sales import sales_bp          # Member 4
# from routes.artists import artists_bp    # Member 1
# from routes.tracks import tracks_bp      # Member 2
# from routes.customers import customers_bp  # Member 3

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")  # needed for flash()

app.register_blueprint(sales_bp)
# app.register_blueprint(artists_bp)
# app.register_blueprint(tracks_bp)
# app.register_blueprint(customers_bp)


@app.route("/")
def home():
    return redirect("/sales/")   # replace with the real dashboard later


if __name__ == "__main__":
    app.run(debug=True)

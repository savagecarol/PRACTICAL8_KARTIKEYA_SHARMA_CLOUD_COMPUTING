from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
import os, requests, pika, json, threading, time

app = Flask(__name__)

# --- Database Configuration ---
db_user = os.getenv("POSTGRES_USER")
db_pass = os.getenv("POSTGRES_PASSWORD")
db_host = os.getenv("POSTGRES_HOST")
db_port = os.getenv("POSTGRES_PORT")
db_name = os.getenv("POSTGRES_DB")

app.config['SQLALCHEMY_DATABASE_URI'] = \
    f'postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Models ---
class Borrow(db.Model):
    __tablename__ = "borrows"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.String(20), nullable=False)
    book_id = db.Column(db.String(20), nullable=False)

    def to_dict(self):
        return dict(id=self.id, student_id=self.student_id, book_id=self.book_id)

with app.app_context():
    db.create_all()

# --- Helper Functions ---
def student_exists(student_id):
    try:
        resp = requests.get(f"http://userservice:5002/users/{student_id}")
        return resp.status_code == 200
    except requests.RequestException:
        return False

def book_exists(book_id):
    try:
        resp = requests.get(f"http://bookservice:5006/books/{book_id}")
        return resp.status_code == 200
    except requests.RequestException:
        return False

# --- RabbitMQ Consumer ---
def consume_messages():
    while True:
        try:
            credentials = pika.PlainCredentials(
                os.getenv("RABBITMQ_USER"),
                os.getenv("RABBITMQ_PASS")
            )
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host="rabbitmq", credentials=credentials)
            )
            channel = connection.channel()
            channel.queue_declare(queue="borrow_book")

            def callback(ch, method, properties, body):
                data = json.loads(body)
                student_id = data["student_id"]
                book_id = data["book_id"]

                print("Processing borrow request:", data)

                # Flask app context needed for DB
                with app.app_context():
                    if not student_exists(student_id):
                        print("Invalid student:", student_id)
                        return
                    
                    if not book_exists(book_id):
                        print("Invalid book:", book_id)
                        return

                    # max 5 active borrows
                    count = Borrow.query.filter_by(student_id=student_id).count()
                    if count >= 5:
                        print("Limit reached for student:", student_id)
                        return

                    borrow = Borrow(student_id=student_id, book_id=book_id)
                    db.session.add(borrow)
                    db.session.commit()

                    print("Saved borrow record.")

            channel.basic_consume(queue="borrow_book", on_message_callback=callback, auto_ack=True)
            print("Waiting for messages from RabbitMQ...")
            channel.start_consuming()

        except pika.exceptions.AMQPConnectionError:
            print("RabbitMQ connection failed, retrying in 5s...")
            time.sleep(5)  # Retry every 5 seconds

# Run consumer in a background thread
threading.Thread(target=consume_messages, daemon=True).start()

# --- API Routes ---
@app.route("/borrow/student/<student_id>")
def get_books(student_id):
    with app.app_context():
        borrows = Borrow.query.filter_by(student_id=student_id).all()
        return jsonify([b.to_dict() for b in borrows])

# --- Main ---
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5004)

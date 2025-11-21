from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
import os

app = Flask(__name__)

db_user = os.getenv("POSTGRES_USER")
db_password = os.getenv("POSTGRES_PASSWORD")
db_host = os.getenv("POSTGRES_HOST")
db_port = os.getenv("POSTGRES_PORT")
db_name = os.getenv("POSTGRES_DB")

app.config["SQLALCHEMY_DATABASE_URI"] = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

class Book(db.Model):
    __tablename__ = "books"
    book_id = db.Column(db.String(20), primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    author = db.Column(db.String(100), nullable=False)

    def to_dict(self):
        return dict(book_id=self.book_id, title=self.title, author=self.author)

with app.app_context():
    db.create_all()

@app.route("/books/add", methods=["POST"])
def add_book():
    data = request.get_json(force=True)
    book = Book(**data)
    db.session.add(book)
    db.session.commit()
    return jsonify(book.to_dict()), 201

@app.route("/books/all", methods=["GET"])
def list_books():
    return jsonify([b.to_dict() for b in Book.query.all()])

@app.route("/books/<book_id>", methods=["PUT"])
def update_book(book_id):
    book = Book.query.get(book_id)
    if not book:
        return jsonify({"error": "Book not found"}), 404
    data = request.get_json(force=True)
    if "title" in data: book.title = data["title"]
    if "author" in data: book.author = data["author"]
    db.session.commit()
    return jsonify(book.to_dict()), 200


@app.route('/books/<book_id>', methods=['GET'])
def get_book(book_id):
    book = Book.query.get(book_id)
    if not book:
        return jsonify({"error": "book not found"}), 404
    return jsonify(book.to_dict()), 200


@app.route("/books/<book_id>", methods=["DELETE"])
def delete_book(book_id):
    book = Book.query.get(book_id)
    if not book:
        return jsonify({"error": "Book not found"}), 404
    db.session.delete(book)
    db.session.commit()
    return jsonify({"message": "Book deleted"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5006)

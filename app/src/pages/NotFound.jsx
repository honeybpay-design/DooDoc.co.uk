import { Link } from "react-router";

export default function NotFound() {
  return (
    <section className="wrap py-28 text-center">
      <p className="eyebrow justify-center">404</p>
      <h1 className="mt-4 text-4xl font-bold sm:text-5xl">We couldn't find that page</h1>
      <p className="mx-auto mt-4 max-w-md text-lg text-muted">It may have moved, or the link might be mistyped.</p>
      <Link to="/" className="btn btn-primary mt-8">Back to the home page</Link>
    </section>
  );
}

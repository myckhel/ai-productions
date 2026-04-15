import Twin from "@/components/twin";

export default function Home() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-gray-100">
      <div className="container mx-auto px-4 py-8">
        <div className="mx-auto max-w-4xl">
          <h1 className="mb-2 text-center text-4xl font-bold text-gray-800">
            Michael Ishola (Digital Twin)
          </h1>
          <p className="mb-8 text-center text-gray-600">
            Forward Deployed Software Engineer
          </p>

          <div className="h-[600px]">
            <Twin />
          </div>

          <footer className="mt-8 text-center text-sm text-gray-500">
            <p></p>
          </footer>
        </div>
      </div>
    </main>
  );
}

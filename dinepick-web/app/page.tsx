import ChatWindow from "@/components/ChatWindow";

export default function Home() {
  return (
    <main className="flex items-center justify-center min-h-screen bg-gradient-to-br from-orange-50 to-amber-50 p-4">
      <div className="w-full max-w-lg h-[90vh] bg-gray-50 rounded-3xl shadow-xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="bg-gradient-to-r from-orange-500 to-amber-500 px-5 py-4 flex items-center gap-3 shrink-0">
          <div className="text-2xl">🍽️</div>
          <div>
            <h1 className="text-white font-bold text-lg leading-tight">DinePick</h1>
            <p className="text-orange-100 text-xs">One great pick. No scrolling.</p>
          </div>
        </div>
        {/* Chat */}
        <ChatWindow />
      </div>
    </main>
  );
}

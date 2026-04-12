interface QuickReplyProps {
  options: string[];
  skipLabel?: string;
  onSelect: (value: string) => void;
}

export default function QuickReply({ options, skipLabel, onSelect }: QuickReplyProps) {
  return (
    <div className="flex flex-wrap gap-2 mt-2">
      {options.map((opt) => (
        <button
          key={opt}
          onClick={() => onSelect(opt)}
          className="px-3 py-2 text-sm bg-white border border-orange-200 text-orange-600 rounded-full hover:bg-orange-50 active:bg-orange-100 transition-colors shadow-sm"
        >
          {opt}
        </button>
      ))}
      {skipLabel && (
        <button
          onClick={() => onSelect(skipLabel)}
          className="px-3 py-2 text-sm bg-gray-50 border border-gray-200 text-gray-500 rounded-full hover:bg-gray-100 transition-colors"
        >
          {skipLabel}
        </button>
      )}
    </div>
  );
}

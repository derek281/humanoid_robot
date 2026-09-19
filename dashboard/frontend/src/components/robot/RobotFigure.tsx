import '../../styles/components/robot/RobotFigure.css';

type RobotFigureProps = {
  size?: 'small' | 'medium' | 'large';
  showLabel?: boolean;
};

export default function RobotFigure({
  size = 'medium',
  showLabel = false,
}: RobotFigureProps) {
  return (
    <div className={`robot-figure robot-figure-${size}`}>
      <img
        src="/robot1.png"
        alt="Humanoid Robot joint layout"
      />

      {showLabel && (
        <div className="robot-figure-label">
          Humanoid Robot
        </div>
      )}
    </div>
  );
}
